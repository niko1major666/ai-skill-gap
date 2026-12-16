"""目标岗位沙盘（what-if）：纯函数，不 import UI、不调 LLM、不读文件。

回答一个具体问题：**「每周投入 X 小时、坚持 N 周，先学哪几项技能，
目标岗位的匹配度能提升多少、能多投多少岗位？」**

口径全部复用现有实现，不引入新公式：

- 匹配度：`SkillGapAnalyzer.weight()`（must=2.0 / nice=1.0，× (1+ln tf)），
  与 `SkillGapAnalyzer.analyze()` 相同的 got_w / total_w * 100，同样四舍五入到 1 位小数；
- 学时：`learning_path.hours_for()`（难度 1..5 → 2 / 4 / 8 / 16 / 24 学时）；
- 硬性要求：岗位行的 `must_skills`（抽取阶段由 `jd_requirements` 判定的结果）；
- 预算：每周小时 × 周数（放不下的进 `skipped`，不硬塞）。

「目标岗位综合匹配度」= 各目标岗位匹配度的算术平均（1 个岗位时即该岗位匹配度）。
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Optional

from src.matcher.learning_path import SKILL_PREREQS, hours_for

# 「可投岗位」门槛：匹配度达到该百分比的岗位才算投得出手
DEFAULT_MATCH_THRESHOLD = 60.0


# ---------------------------------------------------------------- 输入归一化
def _tf(value) -> int:
    """tf（JD 内强调度）归一化：非法值/缺省按 1，最小 1（与 analyzer.weight 口径一致）。"""
    try:
        v = int(float(value if value is not None else 1))
    except (TypeError, ValueError):
        v = 1
    return max(1, v)


def jd_skills_of(job: dict) -> list[dict]:
    """把目标岗位转成分析器输入（与 app._build_jd_skills 同口径）。

    两种入参都接受：

    - 语料行：{"skills": [...], "must_skills": [...], "skill_tf": {...}}
    - 预建：{"jd_skills": [{"skill_id", "name", "is_must", "tf"}]}
      （差距报告页把当次报告用的 jd_skills 直接传进来，含零技能岗位的兜底结果）
    """
    if not isinstance(job, dict):
        return []
    out: list[dict] = []
    built = job.get("jd_skills")
    if built:
        for s in built or []:
            sid = str((s or {}).get("skill_id") or "").strip()
            if not sid:
                continue
            out.append({
                "skill_id": sid,
                "name": str((s or {}).get("name") or sid),
                "is_must": bool((s or {}).get("is_must")),
                "tf": _tf((s or {}).get("tf", 1)),
            })
        return out
    must = set(job.get("must_skills") or [])
    tf_map = job.get("skill_tf") or {}
    for sid in sorted(set(job.get("skills") or [])):
        sid = str(sid or "").strip()
        if not sid:
            continue
        out.append({
            "skill_id": sid,
            "name": sid,
            "is_must": sid in must,
            "tf": _tf(tf_map.get(sid, 1)),
        })
    return out


def job_match_score(analyzer, matched_ids, jd_skills: list[dict]) -> float:
    """单个岗位的匹配度（%），与 `SkillGapAnalyzer.analyze()` 同公式同精度。"""
    matched_ids = matched_ids or ()
    total_w = got_w = 0.0
    for s in jd_skills or []:
        w = analyzer.weight(s)
        total_w += w
        if s["skill_id"] in matched_ids:
            got_w += w
    return round(got_w / total_w * 100, 1) if total_w else 0.0


# ---------------------------------------------------------------- 输出结构
@dataclass
class PlanItem:
    skill_id: str
    name: str
    category: str
    difficulty: int
    hours: int
    cum_hours: int
    delta_match: float
    delta_by_job: dict = field(default_factory=dict)
    jobs_unlocked: Optional[int] = None
    must_jobs: int = 0
    prereq_missing: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SkippedItem:
    skill_id: str
    name: str
    hours: int
    delta_match: float
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class JobOutcome:
    """学完计划后，单个目标岗位的预期。"""
    label: str
    job_id: str
    company: str
    title: str
    current_match: float
    after_match: float
    delta: float
    missing_now: int
    missing_after: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class WhatIfResult:
    current_match: float = 0.0          # 目标岗位综合匹配度（当前）
    after_match: float = 0.0            # 学完计划后的预期
    delta_match: float = 0.0
    hours_per_week: int = 10
    weeks: int = 4
    budget_hours: int = 0
    total_hours: int = 0                # 已排入计划的学时
    weeks_needed: int = 0               # 按每周学时换算需要几周
    target_count: int = 0
    matched_skills: list = field(default_factory=list)
    items: list = field(default_factory=list)      # list[PlanItem]，Δ匹配度降序
    skipped: list = field(default_factory=list)    # list[SkippedItem]，预算不足
    outcomes: list = field(default_factory=list)   # list[JobOutcome]
    jobs_reachable_now: Optional[int] = None       # 未传 rows 时未知（None）
    jobs_reachable_after: Optional[int] = None
    jobs_unlocked: Optional[int] = None
    threshold: float = DEFAULT_MATCH_THRESHOLD

    def to_dict(self) -> dict:
        d = asdict(self)
        d["items"] = [i.to_dict() for i in self.items]
        d["skipped"] = [s.to_dict() for s in self.skipped]
        d["outcomes"] = [o.to_dict() for o in self.outcomes]
        return d


# ---------------------------------------------------------------- 可投岗位增量
def _rows_stats(rows, analyzer, base_ids, after_ids, plan_ids, threshold):
    """一趟扫全语料，同时算出：当前可投数 / 学完后可投数 / 每项技能单独学完的新增可投数。

    单岗位打分口径与 `job_recommender.recommend_jobs()` 完全一致（must/nice 权重 + tf）。
    """
    plan_ids = set(plan_ids or ())
    now = after = 0
    per_skill: Counter = Counter()
    for r in rows or []:
        skills = sorted(set(r.get("skills") or []))
        if not skills:
            continue
        must = set(r.get("must_skills") or [])
        tf_map = r.get("skill_tf") or {}
        total = got_base = got_after = 0.0
        extra: dict = {}
        for sid in skills:
            w = analyzer.weight({"is_must": sid in must, "tf": _tf(tf_map.get(sid, 1))})
            total += w
            if sid in base_ids:
                got_base += w
            if sid in after_ids:
                got_after += w
            if sid not in base_ids:
                extra[sid] = w
        if not total:
            continue
        base_score = round(got_base / total * 100, 1)
        after_score = round(got_after / total * 100, 1)
        if base_score >= threshold:
            now += 1
        if after_score >= threshold:
            after += 1
        if base_score < threshold:
            for sid, w in extra.items():
                if sid in plan_ids and round((got_base + w) / total * 100, 1) >= threshold:
                    per_skill[sid] += 1
    return {"now": now, "after": after, "per_skill": per_skill}


# ---------------------------------------------------------------- 主入口
def simulate_plan(user_skills=(), target_jobs=(), hours_per_week: int = 10,
                  weeks: int = 4, *, analyzer, taxonomy=None, rows=None,
                  threshold: float = DEFAULT_MATCH_THRESHOLD) -> WhatIfResult:
    """目标岗位沙盘：预算内按「Δ匹配度」从高到低排学习方案。

    user_skills: 当前技能集合（名字/别名的文本列表，交给 analyzer.match_user_skills 解析）
    target_jobs: 1..N 个目标岗位（语料行或 {"jd_skills": [...]}，见 `jd_skills_of`）
    hours_per_week: 每周可投入学时（<=0 时按 10 计，与 learning_path 一致）
    weeks: 计划周数（<=0 视为 0 预算）
    rows: 可选，全语料行；只有给了才算「可投岗位增量」（匹配度 >= threshold）
    """
    weekly = int(hours_per_week) if int(hours_per_week or 0) > 0 else 10
    wk = max(0, int(weeks or 0))
    threshold = float(threshold)
    res = WhatIfResult(hours_per_week=weekly, weeks=wk, budget_hours=weekly * wk,
                       threshold=threshold)

    matched = set(analyzer.match_user_skills(list(user_skills or [])))
    res.matched_skills = sorted(matched)

    # 1) 目标岗位 -> 分析器输入（一条技能要求都没有的岗位无法打分，跳过）
    jobs: list = []
    for j in target_jobs or []:
        jd = jd_skills_of(j)
        if jd:
            jobs.append((j if isinstance(j, dict) else {}, jd))
    res.target_count = len(jobs)
    if not jobs:
        return res

    labels, seen_labels = [], set()
    for i, (j, _jd) in enumerate(jobs):
        base = str(j.get("job_id") or j.get("title") or f"job{i + 1}")
        label = base if base not in seen_labels else f"{base}#{i + 1}"
        seen_labels.add(label)
        labels.append(label)

    # 2) 当前匹配度（每岗位 + 综合）
    cur_scores = [job_match_score(analyzer, matched, jd) for _j, jd in jobs]
    cur_avg = round(sum(cur_scores) / len(cur_scores), 1)
    res.current_match = cur_avg

    # 3) 候选技能 = 目标岗位要求 - 已具备
    cand_ids, seen = [], set()
    for _j, jd in jobs:
        for s in jd:
            sid = s["skill_id"]
            if sid in matched or sid in seen:
                continue
            seen.add(sid)
            cand_ids.append(sid)

    # 4) 逐项算「只学它一项」后的匹配度增量（每岗位权重只算一次）
    per_job_w = []
    for _j, jd in jobs:
        wmap: dict = {}
        total = got = 0.0
        for s in jd:
            w = analyzer.weight(s)
            sid = s["skill_id"]
            wmap[sid] = wmap.get(sid, 0.0) + w
            total += w
            if sid in matched:
                got += w
        per_job_w.append((wmap, total, got))

    infos = []
    for sid in cand_ids:
        sk = taxonomy.by_id(sid) if taxonomy is not None else None
        difficulty = int(getattr(sk, "difficulty", 3) or 3)
        delta_by_job, after_scores = {}, []
        must_jobs = 0
        for idx, ((wmap, total, got), (_j, jd)) in enumerate(zip(per_job_w, jobs)):
            score = round((got + wmap.get(sid, 0.0)) / total * 100, 1) if total else 0.0
            after_scores.append(score)
            delta_by_job[labels[idx]] = round(score - cur_scores[idx], 1)
            if any(s["skill_id"] == sid and s["is_must"] for s in jd):
                must_jobs += 1
        after_avg = round(sum(after_scores) / len(after_scores), 1)
        infos.append({
            "skill_id": sid,
            "name": getattr(sk, "name", None) or sid,
            "category": getattr(sk, "category", "") or "",
            "difficulty": difficulty,
            "hours": hours_for(difficulty),
            "delta": round(after_avg - cur_avg, 1),
            "delta_by_job": delta_by_job,
            "must_jobs": must_jobs,
            "prereq_missing": [p for p in SKILL_PREREQS.get(sid, []) if p not in matched],
        })

    # 5) 按 Δ匹配度降序（同 Δ 学时短者优先，再按 id 保证确定性）+ 预算内贪心
    infos.sort(key=lambda x: (-x["delta"], x["hours"], x["skill_id"]))
    used = 0
    items: list = []
    skipped: list = []
    for info in infos:
        if used + info["hours"] <= res.budget_hours:
            used += info["hours"]
            items.append(PlanItem(
                skill_id=info["skill_id"], name=info["name"], category=info["category"],
                difficulty=info["difficulty"], hours=info["hours"], cum_hours=used,
                delta_match=info["delta"], delta_by_job=dict(info["delta_by_job"]),
                must_jobs=info["must_jobs"], prereq_missing=list(info["prereq_missing"]),
            ))
        else:
            skipped.append(SkippedItem(
                skill_id=info["skill_id"], name=info["name"], hours=info["hours"],
                delta_match=info["delta"],
                reason=(f"预算剩余 {max(0, res.budget_hours - used)} 学时，"
                        f"该技能需 {info['hours']} 学时"),
            ))
    res.items, res.skipped = items, skipped
    res.total_hours = used
    res.weeks_needed = math.ceil(used / weekly) if used and weekly else 0

    # 6) 学完后的预期（用真实集合重算，不靠 Δ 累加，避免累计误差）
    after_ids = matched | {it.skill_id for it in items}
    after_scores = [job_match_score(analyzer, after_ids, jd) for _j, jd in jobs]
    res.after_match = round(sum(after_scores) / len(after_scores), 1)
    res.delta_match = round(res.after_match - res.current_match, 1)
    res.outcomes = [
        JobOutcome(
            label=label, job_id=str(j.get("job_id") or ""),
            company=str(j.get("company") or ""), title=str(j.get("title") or ""),
            current_match=cur, after_match=aft, delta=round(aft - cur, 1),
            missing_now=sum(1 for s in jd if s["skill_id"] not in matched),
            missing_after=sum(1 for s in jd if s["skill_id"] not in after_ids),
        )
        for (j, jd), label, cur, aft in zip(jobs, labels, cur_scores, after_scores)
    ]

    # 7) 可投岗位增量（需要全语料 rows）
    if rows:
        stats = _rows_stats(rows, analyzer, matched, after_ids,
                            [it.skill_id for it in items], threshold)
        res.jobs_reachable_now = stats["now"]
        res.jobs_reachable_after = stats["after"]
        res.jobs_unlocked = stats["after"] - stats["now"]
        for it in items:
            it.jobs_unlocked = int(stats["per_skill"].get(it.skill_id, 0))
    return res


# ---------------------------------------------------------------- 文案（纯函数）
def format_whatif_markdown(res: WhatIfResult, top_n: int = 10) -> str:
    """沙盘结果 -> Markdown（页面与导出共用；不依赖 streamlit）。"""
    if not res.target_count:
        return "没有可分析的目标岗位（目标岗位 0 个，或这些岗位都没抽到技能要求）。"
    lines = [
        f"**目标岗位综合匹配度**：{res.current_match}% → **{res.after_match}%**"
        f"（Δ {res.delta_match:+.1f}）",
        f"**预算**：{res.budget_hours} 学时（每周 {res.hours_per_week} 学时 × {res.weeks} 周）"
        f"｜已排入 {res.total_hours} 学时，约需 {res.weeks_needed} 周",
    ]
    if res.jobs_unlocked is not None:
        lines.append(
            f"**可投岗位**（匹配度 ≥ {res.threshold:g}%）：{res.jobs_reachable_now} 个 → "
            f"{res.jobs_reachable_after} 个（+{res.jobs_unlocked}）"
        )
    if not res.items:
        if res.skipped:
            lines.append(f"预算内放不下任何一项（{len(res.skipped)} 项超标），试着加学时或加周数。")
        else:
            lines.append("目标岗位要求的技能你已全部具备，没有需要补的项。")
        return "\n".join(lines)

    lines += ["", "| # | 技能 | Δ匹配度 | 可投岗位增量 | 学时 | 累计学时 |",
              "|---|---|---|---|---|---|"]
    for i, it in enumerate(res.items[:max(1, top_n)], 1):
        unlocked = "—" if it.jobs_unlocked is None else f"+{it.jobs_unlocked}"
        lines.append(
            f"| {i} | {it.name} | +{it.delta_match:.1f} | {unlocked} | {it.hours} | {it.cum_hours} |"
        )
    if len(res.items) > top_n:
        lines.append("")
        lines.append(f"（共 {len(res.items)} 项，此处只列前 {top_n} 项）")
    if res.skipped:
        lines.append("")
        lines.append("**预算外（未排入）**：" + "、".join(
            f"{s.name}（{s.hours} 学时，Δ+{s.delta_match:.1f}）" for s in res.skipped[:5]
        ) + ("…" if len(res.skipped) > 5 else ""))
    return "\n".join(lines)


__all__ = [
    "DEFAULT_MATCH_THRESHOLD",
    "JobOutcome",
    "PlanItem",
    "SkippedItem",
    "WhatIfResult",
    "format_whatif_markdown",
    "jd_skills_of",
    "job_match_score",
    "simulate_plan",
]
