"""`scripts/eval_all.py` 的 must（硬性要求）统计：口径、证据分布与 docs/metrics.md 同步。

口径必须与 `scripts/preflight_new_source.py::must_stats` 一致（分母是全语料岗位数，
含零技能岗位），且 docs/metrics.md §3 的 must 行数字要能被重算复现。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.eval_all import must_stats, render_must_line
from scripts.preflight_new_source import compute_demand
from scripts.preflight_new_source import must_stats as preflight_must_stats
from src.skillkb.loader import Taxonomy

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "data" / "kb" / "skill_taxonomy.yaml"
METRICS = ROOT / "docs" / "metrics.md"
MUST_LINE_PREFIX = "- 硬性要求："
_TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}")


def _span(text: str, sid: str, needle: str) -> tuple[str, int]:
    return (sid, text.index(needle))


def _mock_rows() -> list[dict]:
    """小语料，覆盖三级证据来源 + 零技能岗位。

    1) 句内：must 语气「精通」→ Python / SQL；同句外「了解 … 优先」→ Docker 为 nice
    2) 章节：句内无触发词，落在「任职要求」段落 → Spark
    3) 兜底：句内无触发词、无章节标题，Java 全行业占比 2/5 = 40% ≥ 30% → must
    4) 兜底：同 3（Java 第二次出现，需求占比被抬到 0.4）
    5) 零技能岗位：不参与 must 判定，但仍进分母
    """
    rows = []
    t1 = "岗位要求\n必须精通 Python 与 SQL。了解 Docker 优先。\n"
    rows.append({"text": t1, "skill_spans": [
        _span(t1, "LANG.PYTHON", "Python"), _span(t1, "DB.SQL", "SQL"),
        _span(t1, "TOOL.DOCKER", "Docker")]})
    t2 = "任职要求\nSpark 数据处理\n"
    rows.append({"text": t2, "skill_spans": [_span(t2, "BIGDATA.SPARK", "Spark")]})
    for _ in range(2):
        t = "Java 服务端开发\n"
        rows.append({"text": t, "skill_spans": [_span(t, "LANG.JAVA", "Java")]})
    rows.append({"text": "公司介绍：我们是一家专注技术的好公司\n", "skill_spans": []})
    return rows


def test_must_stats_ratio_and_evidence_distribution():
    stats = must_stats(_mock_rows())
    assert stats["total"] == 5
    assert stats["jobs_with_must"] == 4          # 4/5 岗位可判出 ≥1 项 must
    assert stats["must_ratio"] == pytest.approx(0.8)
    assert stats["must_per_job"] == pytest.approx(1.0)  # 5 项 / 5 岗（含零技能岗位）
    assert stats["evidence"] == {"句内": 2, "章节": 1, "兜底": 2}
    assert set(stats["evidence"]) == {"句内", "章节", "兜底"}


def test_must_stats_matches_preflight_on_same_corpus():
    rows = _mock_rows()
    pre_rows = [{"text": r["text"],
                 "skills": [sid for sid, _ in r["skill_spans"]],
                 "skill_spans": r["skill_spans"]} for r in rows]
    pre = preflight_must_stats(pre_rows, compute_demand(pre_rows))
    stats = must_stats(rows)
    assert stats["total"] == pre["total_rows"]
    assert stats["jobs_with_must"] == pre["jobs_with_must"]
    assert stats["must_ratio"] == pytest.approx(pre["must_ratio"])
    assert stats["must_per_job"] == pytest.approx(pre["must_per_job"])
    assert stats["evidence"] == {k: pre["evidence"].get(k, 0) for k in ("句内", "章节", "兜底")}


def test_must_stats_handles_empty_corpus():
    stats = must_stats([])
    assert stats["total"] == 0
    assert stats["jobs_with_must"] == 0
    assert stats["must_ratio"] == 0.0
    assert stats["must_per_job"] == 0.0
    assert stats["evidence"] == {"句内": 0, "章节": 0, "兜底": 0}


def test_render_must_line_format():
    line = render_must_line({"must_ratio": 0.6, "must_per_job": 1.8,
                             "evidence": {"句内": 7340, "章节": 974, "兜底": 2191}})
    assert line == (
        "- 硬性要求：**60.0%** 的岗位可判出 ≥1 项 must（平均 **1.80** 项/岗；"
        "句内 7340 / 章节 974 / 兜底 2191）")


def test_metrics_md_must_line_matches_eval_corpus():
    """docs/metrics.md §3 的 must 行必须与全语料重算结果一致（且不含时间戳）。"""
    from scripts.eval_all import eval_corpus

    md = METRICS.read_text(encoding="utf-8")
    must_lines = [ln for ln in md.splitlines() if ln.startswith(MUST_LINE_PREFIX)]
    assert len(must_lines) == 1, "§3 应恰好有 1 行 must 统计"

    corpus = eval_corpus(Taxonomy(str(TAXONOMY)))
    must = corpus["must"]
    assert must["total"] == corpus["jobs"]          # 分母 = 全语料岗位数
    assert must_lines[0] == render_must_line(must)

    # 每条 must 证据都会被记一次，故证据总数 == 每岗项数 × 岗位数
    evidence_total = sum(must["evidence"].values())
    assert evidence_total == round(must["must_per_job"] * must["total"])
    assert not _TIMESTAMP_RE.search(md)
