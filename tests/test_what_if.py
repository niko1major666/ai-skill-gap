"""目标岗位沙盘（src/matcher/what_if.py）单测：纯函数，不依赖 streamlit。"""
import json
import re
import subprocess
import sys
from pathlib import Path

from src.matcher.gap_analyzer import SkillGapAnalyzer
from src.matcher.learning_path import hours_for
from src.matcher.what_if import (
    DEFAULT_MATCH_THRESHOLD,
    format_whatif_markdown,
    jd_skills_of,
    job_match_score,
    simulate_plan,
)
from src.skillkb.loader import Taxonomy

ROOT = Path(__file__).resolve().parents[1]
TAX = ROOT / "data" / "kb" / "skill_taxonomy.yaml"

# 1 个目标岗位：4 项要求（2 项 must、1 项 tf=2 的 must、1 项 nice）
JOB = {
    "job_id": "j1", "company": "腾讯", "title": "大模型算法工程师",
    "skills": ["PROG.PYTHON", "FRAMEWORK.PYTORCH", "ML.TRANSFORMER", "AITECH.RAG"],
    "must_skills": ["PROG.PYTHON", "ML.TRANSFORMER"],
    "skill_tf": {"ML.TRANSFORMER": 2},
}
ALL_SKILLS = ["Python", "PyTorch", "Transformer", "RAG"]


def _analyzer() -> tuple:
    tax = Taxonomy(str(TAX))
    return SkillGapAnalyzer(tax), tax


def test_what_if_is_pure_and_does_not_import_streamlit():
    """沙盘必须先有纯函数：模块源码与导入链里都不该出现 streamlit。"""
    src = (ROOT / "src" / "matcher" / "what_if.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(?:import|from)\s+streamlit", src, re.M)
    code = ("import sys; import src.matcher.what_if; "
            "assert 'streamlit' not in sys.modules, sorted(k for k in sys.modules "
            "if 'streamlit' in k)")
    proc = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT),
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-800:]


def test_empty_skill_set_plans_every_requirement():
    analyzer, tax = _analyzer()
    res = simulate_plan([], [JOB], 10, 4, analyzer=analyzer, taxonomy=tax)

    assert res.target_count == 1
    assert res.current_match == 0.0
    assert res.after_match == 100.0
    assert res.delta_match == 100.0
    # 预算 40 学时足够覆盖 8+2+4+8=22 学时 → 4 项全部排入，没有跳过的
    assert len(res.items) == 4 and not res.skipped
    assert res.total_hours == sum(hours_for(tax.by_id(s).difficulty) for s in JOB["skills"])
    assert res.total_hours <= res.budget_hours
    assert res.matched_skills == []
    # 学时口径沿用 learning_path：难度 → 2/4/8/16/24 小时
    assert {i.skill_id: i.hours for i in res.items} == {
        s: hours_for(tax.by_id(s).difficulty) for s in JOB["skills"]
    }
    # 累计学时严格递增，且末项等于总学时
    cum = [i.cum_hours for i in res.items]
    assert cum == sorted(cum) and cum[-1] == res.total_hours


def test_full_skill_set_has_nothing_left_to_learn():
    analyzer, tax = _analyzer()
    res = simulate_plan(ALL_SKILLS, [JOB], 10, 4, analyzer=analyzer, taxonomy=tax)

    assert res.matched_skills == sorted(JOB["skills"])
    assert res.current_match == 100.0
    assert res.after_match == 100.0
    assert res.items == [] and res.skipped == []
    assert res.total_hours == 0 and res.delta_match == 0.0


def test_no_target_job_returns_empty_result():
    analyzer, tax = _analyzer()
    for targets in ([], [{"job_id": "x", "skills": []}], [{"job_id": "y"}]):
        res = simulate_plan(["Python"], targets, 10, 4, analyzer=analyzer, taxonomy=tax)
        assert res.target_count == 0
        assert res.current_match == 0.0 and res.after_match == 0.0
        assert res.items == [] and res.outcomes == []
        assert "没有可分析的目标岗位" in format_whatif_markdown(res)


def test_budget_shortage_skips_items_and_never_overspends():
    analyzer, tax = _analyzer()
    res = simulate_plan([], [JOB], 1, 2, analyzer=analyzer, taxonomy=tax)   # 预算仅 2 学时

    assert res.budget_hours == 2
    assert res.total_hours <= res.budget_hours
    assert len(res.items) + len(res.skipped) == 4          # 候选技能不重不漏
    assert res.skipped, "预算只有 2 学时时应有排不下的技能"
    assert all("预算" in s.reason for s in res.skipped)
    assert all(i.hours <= res.budget_hours for i in res.items)
    # 只排得下 2 学时的 Python（Δ 并列里学时最短者优先）
    assert [i.skill_id for i in res.items] == ["PROG.PYTHON"]
    assert res.weeks_needed == 2


def test_delta_match_is_monotonic_descending():
    analyzer, tax = _analyzer()
    res = simulate_plan(["Python"], [JOB], 10, 4, analyzer=analyzer, taxonomy=tax)

    deltas = [i.delta_match for i in res.items]
    assert len(deltas) >= 3
    assert deltas == sorted(deltas, reverse=True), deltas
    # 最该先学的是 must 且 tf=2 的 Transformer
    assert res.items[0].skill_id == "ML.TRANSFORMER"
    # 单项 Δ 必须是正的（学了只会涨分），且是「只学它一项」的增量
    assert all(d > 0 for d in deltas)
    assert res.items[0].delta_match == round(
        job_match_score(analyzer, {"PROG.PYTHON", "ML.TRANSFORMER"}, jd_skills_of(JOB))
        - res.current_match, 1)


def test_after_match_is_never_below_current():
    analyzer, tax = _analyzer()
    for user in ([], ["Python"], ["Python", "RAG"]):
        for hpw, weeks in ((1, 1), (2, 1), (10, 4), (10, 52)):
            res = simulate_plan(user, [JOB], hpw, weeks, analyzer=analyzer, taxonomy=tax)
            assert res.after_match >= res.current_match, (user, hpw, weeks)
            assert res.delta_match == round(res.after_match - res.current_match, 1)


def test_match_score_reuses_gap_analyzer_formula():
    """沙盘的匹配度口径 = SkillGapAnalyzer.analyze()（must/nice 权重 + tf），不得另起一套。"""
    analyzer, tax = _analyzer()
    jd = jd_skills_of(JOB)
    matched = set(analyzer.match_user_skills(["Python"]))
    assert job_match_score(analyzer, matched, jd) == analyzer.analyze(["Python"], jd).match_score
    assert job_match_score(analyzer, set(), jd) == 0.0
    assert job_match_score(analyzer, set(), []) == 0.0


def test_jobs_unlocked_counts_rows_crossing_threshold():
    analyzer, tax = _analyzer()
    rows = [
        # 现在 50%，学完 PyTorch → 100%：可投 +1
        {"job_id": "r1", "skills": ["PROG.PYTHON", "FRAMEWORK.PYTORCH"],
         "must_skills": ["PROG.PYTHON", "FRAMEWORK.PYTORCH"], "skill_tf": {}},
        # 现在 66.7%，早就可投：不计入增量
        {"job_id": "r2", "skills": ["PROG.PYTHON", "AITECH.RAG"],
         "must_skills": ["PROG.PYTHON"], "skill_tf": {}},
        # 缺的 Scala 不在目标岗位计划里：学完也还是 33.3%
        {"job_id": "r3", "skills": ["PROG.PYTHON", "PROG.SCALA"],
         "must_skills": ["PROG.SCALA"], "skill_tf": {}},
    ]
    res = simulate_plan(["Python"], [JOB], 10, 4, analyzer=analyzer, taxonomy=tax,
                        rows=rows, threshold=DEFAULT_MATCH_THRESHOLD)

    assert res.jobs_reachable_now == 1
    assert res.jobs_reachable_after == 2
    assert res.jobs_unlocked == 1
    unlocked = {i.skill_id: i.jobs_unlocked for i in res.items}
    assert unlocked == {"ML.TRANSFORMER": 0, "FRAMEWORK.PYTORCH": 1, "AITECH.RAG": 0}
    # 不给 rows 时增量未知，保持 None（页面据此隐藏该列）
    no_rows = simulate_plan(["Python"], [JOB], 10, 4, analyzer=analyzer, taxonomy=tax)
    assert no_rows.jobs_unlocked is None and no_rows.jobs_reachable_now is None
    assert all(i.jobs_unlocked is None for i in no_rows.items)


def test_multiple_target_jobs_use_average_and_per_job_outcomes():
    analyzer, tax = _analyzer()
    job2 = {"job_id": "j2", "company": "阿里", "title": "推荐算法工程师",
            "skills": ["PROG.PYTHON", "BIGDATA.PANDAS"],
            "must_skills": ["BIGDATA.PANDAS"], "skill_tf": {}}
    res = simulate_plan(["Python"], [JOB, job2], 10, 4, analyzer=analyzer, taxonomy=tax)

    s1 = job_match_score(analyzer, {"PROG.PYTHON"}, jd_skills_of(JOB))
    s2 = job_match_score(analyzer, {"PROG.PYTHON"}, jd_skills_of(job2))
    assert (s1, s2) == (27.1, 33.3)
    assert res.target_count == 2
    assert res.current_match == round((s1 + s2) / 2, 1)
    assert [o.label for o in res.outcomes] == ["j1", "j2"]
    assert [o.current_match for o in res.outcomes] == [s1, s2]
    assert all(o.after_match >= o.current_match for o in res.outcomes)
    assert set(res.items[0].delta_by_job) == {"j1", "j2"}
    assert any(i.skill_id == "BIGDATA.PANDAS" for i in res.items)


def test_jd_skills_of_accepts_corpus_row_and_prebuilt():
    row_form = jd_skills_of(JOB)
    built = [{"skill_id": s, "name": s, "is_must": s in JOB["must_skills"],
              "tf": JOB["skill_tf"].get(s, 1)} for s in sorted(JOB["skills"])]
    assert row_form == sorted(jd_skills_of({"jd_skills": built}),
                              key=lambda s: s["skill_id"])
    assert jd_skills_of({}) == [] and jd_skills_of(None) == []
    # tf 非法值按 1 处理（不炸也不改口径）
    assert jd_skills_of({"skills": ["PROG.PYTHON"], "skill_tf": {"PROG.PYTHON": "abc"}})[0]["tf"] == 1


def test_result_is_json_serializable_and_formats_markdown():
    analyzer, tax = _analyzer()
    res = simulate_plan(["Python"], [JOB], 10, 4, analyzer=analyzer, taxonomy=tax,
                        rows=[{"job_id": "r1", "skills": ["PROG.PYTHON", "FRAMEWORK.PYTORCH"],
                               "must_skills": ["FRAMEWORK.PYTORCH"], "skill_tf": {}}])
    data = json.loads(json.dumps(res.to_dict(), ensure_ascii=False))
    assert data["current_match"] == res.current_match
    assert data["items"][0]["skill_id"] == res.items[0].skill_id
    assert set(data["items"][0]) >= {"skill_id", "name", "delta_match", "jobs_unlocked",
                                     "hours", "cum_hours"}

    md = format_whatif_markdown(res)
    assert "目标岗位综合匹配度" in md and "可投岗位" in md
    assert "| # | 技能 | Δ匹配度 | 可投岗位增量 | 学时 | 累计学时 |" in md
    assert "Transformer" in md

