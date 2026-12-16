"""技能需求周报：生成 `docs/weekly_pulse.md`。

用法：
    python scripts/weekly_pulse.py                    # 近 7 天
    python scripts/weekly_pulse.py --days 7 --top 10  # 自定义窗口/榜单长度

只读两个文件：`data/processed/jobs.jsonl` 与 `data/processed/job_freshness.json`。

口径：
- 基准时间 `as_of` = 语料中最新的 `last_seen_at`（与 `scripts/source_health.py` 一致），
  报告的「近 N 天」一律相对 `as_of` 计算，**不写当前时间** → CI 重跑零 diff。
- 技能需求沿用 `RuleBaselineExtractor`（`data/kb/skill_taxonomy.yaml` 规则词表），不另造词表。
- 占比分母是「该组全部在架岗位数」（含零技能岗位），与 `src/data/skill_stats.py` 同口径。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.freshness import load_state, parse_time  # noqa: E402
from src.data.source_health import source_label  # noqa: E402
from src.extractor.rule_baseline import RuleBaselineExtractor  # noqa: E402
from src.skillkb.loader import Taxonomy  # noqa: E402

DEFAULT_JOBS = ROOT / "data" / "processed" / "jobs.jsonl"
DEFAULT_STATE = ROOT / "data" / "processed" / "job_freshness.json"
DEFAULT_OUT = ROOT / "docs" / "weekly_pulse.md"
DEFAULT_TAXONOMY = ROOT / "data" / "kb" / "skill_taxonomy.yaml"

DEFAULT_DAYS = 7
DEFAULT_TOP = 10
DEFAULT_MIN_SUPPORT = 3   # 上升榜最小样本：1~2 条 JD 的偶然命中不刷榜
MAX_LINES = 120           # 文档规模上限（超出只保留 Top10）


def _pct(part: int, total: int) -> float:
    """占比（4 位小数，与 source_health/skill_stats 一致）。"""
    return round(part / total, 4) if total else 0.0


def resolve_as_of(jobs: Iterable[dict], as_of=None) -> Optional[datetime]:
    """基准时间：显式 `as_of` 优先，否则取语料最大的 `last_seen_at`。

    两者都没有时返回 None（**不退回 now()**，保证空语料下输出仍然确定）。
    """
    explicit = parse_time(as_of)
    if explicit is not None:
        return explicit
    seen = [parse_time((r or {}).get("last_seen_at")) for r in jobs]
    seen = [x for x in seen if x is not None]
    return max(seen) if seen else None


def load_jobs(path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"找不到语料：{p}（先运行 python -m src.data.build_dataset）")
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]


def extract_skills(jobs, taxonomy_path=DEFAULT_TAXONOMY) -> tuple[dict, dict]:
    """返回 ({job_id: [skill_id...]}, {skill_id: name})。

    文本取法与 `scripts/source_health.py` 的零技能统计一致：`jd_clean` 优先，退回 `jd_text`。
    """
    tax = Taxonomy(str(taxonomy_path))
    rule = RuleBaselineExtractor(tax)
    names = {sk.id: sk.name for sk in tax.all_skills()}
    by_job: dict[str, list[str]] = {}
    for j in jobs or []:
        text = (j or {}).get("jd_clean") or (j or {}).get("jd_text", "")
        job_id = str((j or {}).get("job_id") or "")
        spans, _ = rule.extract(job_id, str(text or ""))
        by_job[job_id] = sorted({s.skill_id for s in spans})
    return by_job, names


def build_pulse(jobs: Iterable[dict], *, state: Optional[dict] = None,
                skills_by_job: Optional[dict] = None, skill_names: Optional[dict] = None,
                as_of=None, days: int = DEFAULT_DAYS, top_n: int = DEFAULT_TOP,
                min_support: int = DEFAULT_MIN_SUPPORT) -> dict:
    """计算周报数据（纯函数）。

    - 窗口：`[as_of - days, as_of]`，**两端都包含**；`first_seen_at` 恰好落在第 days 天前
      的岗位算「近 days 天新增」，再早 1 秒则落到「前 days 天新增」桶。
    - 新增 = `first_seen_at`（缺失时退回 `last_seen_at`）落在窗口内；
      前一周 = `[as_of - 2*days, as_of - days)`；
      停更 = 在架但 `last_seen_at` 早于窗口起点（窗口内一次都没再抓到）；
      已消失 = `job_freshness.json` 中 `active=false`（往期存在、本轮不在语料）。
    - `first_seen_at` / `last_seen_at` 都没有的岗位记为 `unknown_time_jobs`，不猜时间。
    """
    rows = [dict(r or {}) for r in (jobs or [])]
    days = max(1, int(days or DEFAULT_DAYS))
    top_n = max(1, int(top_n or DEFAULT_TOP))
    min_support = max(1, int(min_support or DEFAULT_MIN_SUPPORT))
    skills_by_job = dict(skills_by_job or {})
    skill_names = dict(skill_names or {})

    as_of_dt = resolve_as_of(rows, as_of)
    start_dt = (as_of_dt - timedelta(days=days)) if as_of_dt else None
    prev_start_dt = (as_of_dt - timedelta(days=2 * days)) if as_of_dt else None

    per_source: dict[str, Counter] = defaultdict(Counter)
    totals: Counter = Counter()
    new_rows: list[dict] = []

    for row in rows:
        source = str(row.get("source") or "")
        bucket = per_source[source]
        bucket["jobs"] += 1
        first = parse_time(row.get("first_seen_at")) or parse_time(row.get("last_seen_at"))
        last = parse_time(row.get("last_seen_at"))
        if first is None and last is None:
            totals["unknown_time_jobs"] += 1
            bucket["unknown_time_jobs"] += 1
        if start_dt is not None and first is not None:
            if first >= start_dt:                      # 含第 days 天边界
                totals["new_jobs"] += 1
                bucket["new_jobs"] += 1
                new_rows.append(row)
            elif first >= prev_start_dt:
                totals["prev_new_jobs"] += 1
                bucket["prev_new_jobs"] += 1
        if start_dt is not None and last is not None and last < start_dt:
            totals["stale_jobs"] += 1
            bucket["stale_jobs"] += 1

    vanished_by_source: Counter = Counter()
    for entry in ((state or {}).get("jobs") or {}).values():
        if isinstance(entry, dict) and not entry.get("active", True):
            vanished_by_source[str(entry.get("source") or "")] += 1

    all_cnt: Counter = Counter()
    new_cnt: Counter = Counter()
    for row in rows:
        all_cnt.update(set(skills_by_job.get(str(row.get("job_id") or "")) or ()))
    for row in new_rows:
        new_cnt.update(set(skills_by_job.get(str(row.get("job_id") or "")) or ()))
    n_all, n_new = len(rows), len(new_rows)

    def _name(sid: str) -> str:
        return str(skill_names.get(sid, sid))

    def _rank(counter: Counter, total: int, limit: int, *, other: Counter,
              other_total: int, other_field: str) -> list[dict]:
        """Top N：`share` 是本组占比，`other_field` 是另一组（新岗位 / 全量）的同一技能占比。"""
        ordered = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
        return [{"skill_id": sid, "name": _name(sid), "jobs": cnt,
                 "share": _pct(cnt, total),
                 other_field: _pct(other.get(sid, 0), other_total)}
                for sid, cnt in ordered]

    rising = []
    for sid, cnt in new_cnt.items():
        if cnt < min_support:
            continue
        new_share = _pct(cnt, n_new)
        all_share = _pct(all_cnt.get(sid, 0), n_all)
        delta = round(new_share - all_share, 4)
        if delta <= 0:                      # 只留「上升」，占比回落的不入榜
            continue
        rising.append({"skill_id": sid, "name": _name(sid), "jobs": cnt,
                       "new_share": new_share, "all_share": all_share, "delta": delta})
    rising.sort(key=lambda x: (-x["delta"], -x["jobs"], x["skill_id"]))
    rising = rising[:top_n]

    companies = Counter(str(r.get("company_norm") or r.get("company") or "")
                        for r in new_rows)
    top_companies = [{"company": name or "（未知）", "jobs": cnt}
                     for name, cnt in sorted(companies.items(),
                                             key=lambda kv: (-kv[1], kv[0]))[:5]]

    sources = []
    for source in sorted(set(per_source) | set(vanished_by_source)):
        bucket = per_source.get(source) or Counter()
        new_jobs, prev_new = bucket["new_jobs"], bucket["prev_new_jobs"]
        sources.append({
            "source": source,
            "label": source_label(source),
            "jobs": bucket["jobs"],
            "new_jobs": new_jobs,
            "prev_new_jobs": prev_new,
            "delta": new_jobs - prev_new,
            "stale_jobs": bucket["stale_jobs"],
            "vanished_jobs": vanished_by_source.get(source, 0),
        })
    sources.sort(key=lambda x: (-x["delta"], -x["new_jobs"], x["source"]))

    total_jobs = len(rows)
    vanished = sum(vanished_by_source.values())
    return {
        "as_of": as_of_dt.isoformat() if as_of_dt else "",
        "window_start": start_dt.isoformat() if start_dt else "",
        "days": days,
        "top_n": top_n,
        "min_support": min_support,
        "totals": {
            "jobs": total_jobs,
            "companies": len({str(r.get("company_norm") or r.get("company") or "")
                              for r in rows}),
            "sources": len(per_source),
            "new_jobs": totals["new_jobs"],
            "new_ratio": _pct(totals["new_jobs"], total_jobs),
            "prev_new_jobs": totals["prev_new_jobs"],
            "new_delta": totals["new_jobs"] - totals["prev_new_jobs"],
            "stale_jobs": totals["stale_jobs"],
            "stale_ratio": _pct(totals["stale_jobs"], total_jobs),
            "unknown_time_jobs": totals["unknown_time_jobs"],
            "vanished_jobs": vanished,
        },
        "new_companies": top_companies,
        "skill_new": _rank(new_cnt, n_new, top_n, other=all_cnt, other_total=n_all,
                           other_field="all_share"),
        "skill_all": _rank(all_cnt, n_all, top_n, other=new_cnt, other_total=n_new,
                           other_field="new_share"),
        "rising": rising,
        "sources": sources,
    }


def _fmt_pct(value) -> str:
    return "-" if value is None else f"{value:.1%}"


def _fmt_delta(n: int) -> str:
    return f"+{n}" if n > 0 else str(n)


def render_markdown(report: dict) -> str:
    """渲染为稳定、可 diff 的 Markdown（首行写明 as_of 口径）。"""
    t = report["totals"]
    days = report["days"]
    as_of = report["as_of"] or "（无）"
    start = report["window_start"] or "（无）"
    lines = [
        f"<!-- weekly_pulse · as_of={as_of}（= 语料 max(last_seen_at)，与 docs/source_health.md 同口径）"
        f" · 近 {days} 天窗口=[{start}, {as_of}]（含两端） -->",
        "",
        "# 技能需求周报（自动生成）",
        "",
        "> 由 `python scripts/weekly_pulse.py` 生成；技能口径沿用 `RuleBaselineExtractor`"
        "（`data/kb/skill_taxonomy.yaml`），不另造词表。",
        f"> 基准 `as_of` = 语料 max(`last_seen_at`)：`{as_of}`；报告的「近 {days} 天」都相对它计算，"
        "不写当前时间 → CI 重跑零 diff。",
        "",
    ]
    if not report["as_of"]:
        lines += ["> ⚠️ 语料为空或缺少可解析的 `last_seen_at`，基准时间不可得，以下差分全部为 0。", ""]

    lines += [
        "## 总览",
        "",
        f"- 基准 as_of：`{as_of}`；窗口：近 **{days}** 天 `[{start}, {as_of}]`（含两端）",
        f"- 在架岗位：**{t['jobs']}** 条 / **{t['companies']}** 家公司 / **{t['sources']}** 个来源",
        f"- 近 {days} 天新增：**{t['new_jobs']}** 条（{_fmt_pct(t['new_ratio'])}）；"
        f"前 {days} 天新增：**{t['prev_new_jobs']}** 条（环比 {_fmt_delta(t['new_delta'])}）",
        f"- 停更（在架但近 {days} 天未再抓到）：**{t['stale_jobs']}** 条"
        f"（{_fmt_pct(t['stale_ratio'])}）",
        f"- 往期存在、本轮已消失（`job_freshness.json` 里 `active=false`）：**{t['vanished_jobs']}** 条",
    ]
    if t["unknown_time_jobs"]:
        lines.append(f"- 时间字段缺失（`first_seen_at` / `last_seen_at` 均无）："
                     f"**{t['unknown_time_jobs']}** 条（不计入新增 / 停更）")

    lines += ["", f"## 近 {days} 天新增岗位", ""]
    if report["new_companies"]:
        lines.append("- Top 公司：" + " / ".join(
            f"{c['company']}（{c['jobs']}）" for c in report["new_companies"]))
    active = sorted((s for s in report["sources"] if s["new_jobs"]),
                    key=lambda s: (-s["new_jobs"], s["source"]))
    if active:
        lines.append("- Top 来源：" + " / ".join(
            f"{s['label']}（{s['new_jobs']}）" for s in active[:5]))
    if not report["new_companies"] and not active:
        lines.append(f"- 近 {days} 天没有新增岗位。")

    lines += [
        "",
        f"## 新岗位技能 Top{report['top_n']}（vs 全量）",
        "",
        "| # | 技能 | 新岗位数 | 新岗位占比 | 全量占比 |",
        "|---:|---|---:|---:|---:|",
    ]
    for i, s in enumerate(report["skill_new"], 1):
        lines.append(f"| {i} | {s['name']} (`{s['skill_id']}`) | {s['jobs']} | "
                     f"{_fmt_pct(s['share'])} | {_fmt_pct(s.get('all_share'))} |")
    if not report["skill_new"]:
        lines.append("| - | 无 | - | - | - |")

    lines += [
        "",
        f"## 全量技能 Top{report['top_n']}（对照）",
        "",
        "| # | 技能 | 在架岗位数 | 全量占比 | 新岗位占比 |",
        "|---:|---|---:|---:|---:|",
    ]
    for i, s in enumerate(report["skill_all"], 1):
        lines.append(f"| {i} | {s['name']} (`{s['skill_id']}`) | {s['jobs']} | "
                     f"{_fmt_pct(s['share'])} | {_fmt_pct(s.get('new_share'))} |")
    if not report["skill_all"]:
        lines.append("| - | 无 | - | - | - |")

    lines += [
        "",
        f"## 上升最快技能（新岗位占比 − 全量占比，新岗位样本 ≥ {report['min_support']}）",
        "",
        "| # | 技能 | 新岗位数 | 新岗位占比 | 全量占比 | 提升 |",
        "|---:|---|---:|---:|---:|---:|",
    ]
    for i, s in enumerate(report["rising"], 1):
        lines.append(f"| {i} | {s['name']} (`{s['skill_id']}`) | {s['jobs']} | "
                     f"{_fmt_pct(s['new_share'])} | {_fmt_pct(s['all_share'])} | {s['delta']:+.1%} |")
    if not report["rising"]:
        lines.append(f"| - | 无（新岗位命中样本不足 {report['min_support']}） | - | - | - | - |")

    lines += [
        "",
        f"## 分源增减（近 {days} 天新增 vs 前 {days} 天新增）",
        "",
        f"| 来源 | 在架 | 近{days}天新增 | 前{days}天新增 | 增减 | 停更 | 已消失 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for s in report["sources"]:
        lines.append(f"| {s['label']} (`{s['source']}`) | {s['jobs']} | {s['new_jobs']} | "
                     f"{s['prev_new_jobs']} | {_fmt_delta(s['delta'])} | {s['stale_jobs']} | "
                     f"{s['vanished_jobs']} |")

    lines += [
        "",
        "## 口径",
        "",
        f"- `as_of` = 语料 max(`last_seen_at`)（与 `docs/source_health.md` 同口径）；"
        f"窗口 `[as_of-{days}d, as_of]` 两端都算，正好第 {days} 天前的岗位算新增。",
        f"- 新增 = `first_seen_at`（缺失时退回 `last_seen_at`）落在窗口内；"
        f"「前 {days} 天新增」= 落在 `[as_of-{2 * days}d, as_of-{days}d)`。",
        f"- 停更 = 在架但 `last_seen_at` 早于窗口起点（近 {days} 天一次都没再抓到）；"
        "语料是分批快照、多数来源未被重抓，所以该口径偏保守。",
        "- 已消失 = `job_freshness.json` 里 `active=false`（往期存在、本轮不在 `jobs.jsonl`）。",
        "- 技能占比 = 命中该技能的岗位数 / 该组全部在架岗位数（含零技能岗位），"
        "技能来自 `RuleBaselineExtractor` 规则词表。",
        "- 上升最快 = 新岗位占比 − 全量占比降序（差值相同按新岗位数降序、技能 id 升序），"
        f"只统计新岗位命中数 ≥ {report['min_support']} 且差值为正的技能。",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="生成技能需求周报")
    ap.add_argument("--jobs", default=str(DEFAULT_JOBS))
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS)
    ap.add_argument("--top", type=int, default=DEFAULT_TOP)
    ap.add_argument("--min-support", type=int, default=DEFAULT_MIN_SUPPORT)
    ap.add_argument("--as-of", default=None, help="基准时间（默认取语料最新 last_seen_at）")
    args = ap.parse_args(argv)

    jobs = load_jobs(args.jobs)
    state = load_state(args.state)
    skills, names = extract_skills(jobs, args.taxonomy)
    report = build_pulse(jobs, state=state, skills_by_job=skills, skill_names=names,
                         as_of=args.as_of, days=args.days, top_n=args.top,
                         min_support=args.min_support)
    md = render_markdown(report)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(md)

    t = report["totals"]
    print(f"技能周报 -> {out}（{len(md.splitlines())} 行）")
    print(f"as_of {report['as_of']} / 在架 {t['jobs']} / 近{report['days']}天新增 "
          f"{t['new_jobs']} / 停更 {t['stale_jobs']} / 已消失 {t['vanished_jobs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
