"""技能需求周报（scripts/weekly_pulse.py）：窗口边界、空语料、缺时间字段、排序与确定性。"""
import json
import pathlib

import pytest

from scripts.weekly_pulse import (
    MAX_LINES,
    build_pulse,
    main,
    render_markdown,
    resolve_as_of,
)

ROOT_REPO = pathlib.Path(__file__).resolve().parents[1]

AS_OF = "2026-11-09T00:00:00+00:00"
START = "2026-11-02T00:00:00+00:00"       # as_of - 7d
OLD = "2026-10-12T00:00:00+00:00"
PREV = "2026-10-28T00:00:00+00:00"        # 落在 [as_of-14d, as_of-7d)


def _job(job_id, *, source="tencent", first=None, last=None, company="公司A", **extra):
    row = {"job_id": job_id, "source": source, "company": company}
    if first is not None:
        row["first_seen_at"] = first
    if last is not None:
        row["last_seen_at"] = last
    row.update(extra)
    return row


def test_as_of_comes_from_corpus_max_last_seen_not_wall_clock():
    jobs = [_job("a", first=OLD, last=OLD),
            _job("b", first="2026-10-20T00:00:00+00:00", last="2026-10-20T00:00:00+00:00")]
    report = build_pulse(jobs)
    assert resolve_as_of(jobs).isoformat() == "2026-10-20T00:00:00+00:00"
    assert report["as_of"] == "2026-10-20T00:00:00+00:00"
    assert report["window_start"] == "2026-10-13T00:00:00+00:00"
    # b 自己就是窗口里的最新一条；a 落在「前 7 天」桶
    assert report["totals"]["new_jobs"] == 1
    assert report["totals"]["prev_new_jobs"] == 1
    assert resolve_as_of(jobs, AS_OF).isoformat() == AS_OF   # 显式 as_of 优先


def test_window_boundary_counts_exactly_the_seventh_day():
    jobs = [
        _job("edge", first=START, last=AS_OF),                                  # 正好第 7 天
        _job("too_early", first="2026-11-01T23:59:59+00:00",
             last="2026-11-01T23:59:59+00:00"),                                 # 差 1 秒
    ]
    report = build_pulse(jobs, as_of=AS_OF)
    assert report["window_start"] == START
    totals = report["totals"]
    assert totals["new_jobs"] == 1
    assert totals["prev_new_jobs"] == 1
    assert totals["stale_jobs"] == 1                 # too_early 近 7 天没再抓到
    src = report["sources"][0]
    assert (src["new_jobs"], src["prev_new_jobs"], src["delta"]) == (1, 1, 0)


def test_empty_corpus_is_safe_and_deterministic():
    report = build_pulse([])
    assert report["as_of"] == "" and report["window_start"] == ""
    totals = report["totals"]
    assert (totals["jobs"], totals["new_jobs"], totals["stale_jobs"],
            totals["vanished_jobs"], totals["unknown_time_jobs"]) == (0, 0, 0, 0, 0)
    md = render_markdown(report)
    assert "语料为空" in md
    assert md.splitlines()[0].startswith("<!-- weekly_pulse")
    assert render_markdown(build_pulse([])) == md


def test_missing_freshness_fields_are_unknown_not_guessed():
    jobs = [
        {"job_id": "x1", "source": "tencent", "company": "公司A"},
        {"job_id": "x2", "source": "tencent", "company": "公司A"},
        _job("y", first=AS_OF, last=AS_OF),
    ]
    report = build_pulse(jobs)
    totals = report["totals"]
    assert report["as_of"] == AS_OF
    assert totals["unknown_time_jobs"] == 2
    assert totals["new_jobs"] == 1
    assert totals["stale_jobs"] == 0                 # 缺时间不猜「停更」
    assert totals["jobs"] == 3
    assert "时间字段缺失" in render_markdown(report)


def test_rising_skills_min_support_ordering_and_tiebreak():
    old = [_job(f"old{i}", first=OLD, last=OLD) for i in range(10)]
    new = [_job(f"new{i}", first=AS_OF, last=AS_OF) for i in range(5)]
    skills = {
        "old0": ["S_A", "S_B", "S_D"], "old1": ["S_A", "S_D"], "old2": ["S_A", "S_D"],
        "old3": ["S_A", "S_G"], "old4": ["S_A", "S_G"], "old5": ["S_A", "S_G"],
        "old6": ["S_A"], "old7": ["S_A"], "old8": ["S_A"], "old9": ["S_A"],
        "new0": ["S_A", "S_B", "S_D", "S_G"], "new1": ["S_A", "S_B", "S_D", "S_G"],
        "new2": ["S_A", "S_B", "S_D", "S_G"], "new3": ["S_A"], "new4": ["S_C"],
    }
    report = build_pulse(old + new, skills_by_job=skills, skill_names={"S_B": "技能B"})
    rising = report["rising"]
    # S_A 全量更高、新岗位占比反而下降 → 不算「上升」；S_C 新岗位只命中 1 条 → 不达样本线
    assert [r["skill_id"] for r in rising] == ["S_B", "S_D", "S_G"]
    assert rising[0]["delta"] == 0.3333
    assert rising[0]["jobs"] == 3 and rising[0]["name"] == "技能B"
    assert (rising[0]["new_share"], rising[0]["all_share"]) == (0.6, 0.2667)
    # 差值相同且新岗位数相同 → 按技能 id 升序（S_D < S_G）
    assert rising[1]["delta"] == rising[2]["delta"] == 0.2
    assert [r["jobs"] for r in rising] == [3, 3, 3]


def test_skill_shares_use_all_active_jobs_as_denominator():
    jobs = [_job("n1", first=AS_OF, last=AS_OF), _job("n2", first=AS_OF, last=AS_OF),
            _job("o1", first=OLD, last=OLD), _job("o2", first=OLD, last=OLD)]
    skills = {"n1": ["S_A"], "o1": ["S_A"], "o2": ["S_A"]}        # n2 是零技能岗位
    report = build_pulse(jobs, skills_by_job=skills)
    top_new = report["skill_new"][0]
    assert top_new["jobs"] == 1
    assert top_new["share"] == 0.5            # 1 / 2（含零技能岗位）
    assert top_new["all_share"] == 0.75       # 3 / 4
    top_all = report["skill_all"][0]
    assert (top_all["jobs"], top_all["share"], top_all["new_share"]) == (3, 0.75, 0.5)


def test_source_delta_order_includes_sources_that_only_vanished():
    jobs = [
        _job("a1", source="alpha", first=AS_OF, last=AS_OF),
        _job("a2", source="alpha", first=AS_OF, last=AS_OF),
        _job("b1", source="beta", first=PREV, last=PREV),
        _job("b2", source="beta", first=PREV, last=PREV),
        _job("b3", source="beta", first=PREV, last=PREV),
    ]
    state = {"jobs": {
        "a1": {"active": True, "source": "alpha"},
        "gone1": {"active": False, "source": "beta"},
        "gone2": {"active": False, "source": "gamma"},
    }}
    report = build_pulse(jobs, state=state, as_of=AS_OF)
    rows = {s["source"]: s for s in report["sources"]}
    assert [s["source"] for s in report["sources"]] == ["alpha", "gamma", "beta"]
    assert (rows["alpha"]["new_jobs"], rows["alpha"]["delta"]) == (2, 2)
    assert (rows["beta"]["new_jobs"], rows["beta"]["prev_new_jobs"],
            rows["beta"]["delta"]) == (0, 3, -3)
    assert (rows["gamma"]["jobs"], rows["gamma"]["vanished_jobs"]) == (0, 1)
    assert report["totals"]["vanished_jobs"] == 2
    assert report["totals"]["new_delta"] == -1


def test_same_input_gives_byte_identical_markdown():
    jobs = [_job(f"j{i}", source=f"src{i % 3}", first=OLD, last=OLD) for i in range(6)]
    jobs += [_job(f"n{i}", source=f"src{i % 3}", first=AS_OF, last=AS_OF) for i in range(4)]
    skills = {f"n{i}": ["S_A", "S_B"] for i in range(3)}
    skills.update({"j0": ["S_A"], "n3": ["S_B"]})
    state = {"jobs": {"j0": {"active": True, "source": "src0"},
                      "zombie": {"active": False, "source": "src9"}}}

    first = render_markdown(build_pulse(jobs, state=state, skills_by_job=skills))
    second = render_markdown(build_pulse(list(reversed(jobs)), state=state, skills_by_job=skills))
    assert first == second
    assert first.encode("utf-8") == second.encode("utf-8")
    dumps = [json.dumps(build_pulse(jobs, state=state, skills_by_job=skills),
                        sort_keys=True, ensure_ascii=False) for _ in range(2)]
    assert dumps[0] == dumps[1]


def test_markdown_first_line_states_as_of_and_doc_stays_within_budget():
    old = [_job(f"old{i}", source=f"src{i % 12:02d}", first=OLD, last=OLD,
                company=f"公司{i % 7}") for i in range(100)]
    new = [_job(f"new{i}", source=f"src{i % 12:02d}", first=AS_OF, last=AS_OF,
                company=f"公司{i % 7}") for i in range(36)]
    skills = {f"old{i}": (["SK_OLD"] + ([f"R{i // 3:02d}"] if i < 36 else []))
              for i in range(100)}
    skills.update({f"new{i}": [f"R{i % 12:02d}"] for i in range(36)})
    report = build_pulse(old + new, skills_by_job=skills, as_of=AS_OF)
    assert len(report["skill_new"]) == 10 and len(report["skill_all"]) == 10   # 只列 Top10
    assert len(report["rising"]) == 10        # 12 个候选，截断到 Top10

    md = render_markdown(report)
    lines = md.splitlines()
    assert lines[0].startswith(f"<!-- weekly_pulse · as_of={AS_OF}")
    assert f"近 7 天窗口=[{START}, {AS_OF}]" in lines[0]
    assert len(lines) <= MAX_LINES
    assert "\r" not in md
    assert "## 分源增减" in md and "## 口径" in md


def test_script_has_no_wall_clock_or_hardcoded_path():
    source = (ROOT_REPO / "scripts" / "weekly_pulse.py").read_text(encoding="utf-8")
    for token in ("datetime.now", "utcnow", "time.time", "D:\\", "D:/"):
        assert token not in source, f"weekly_pulse.py 不应出现 {token!r}"
    assert source.index("sys.path.insert(0, str(ROOT))") < source.index("from src.data")


TAXONOMY_YAML = """\
categories:
  - id: PROG
    name: 编程语言
  - id: ENGINEERING
    name: 工程能力
skills:
  - id: PROG.PYTHON
    name: Python
    category: PROG
    aliases: [python]
  - id: ENGINEERING.K8S
    name: Kubernetes
    category: ENGINEERING
    aliases: [kubernetes, k8s]
"""


def test_main_writes_markdown_and_is_reproducible(tmp_path):
    jobs = [
        {"job_id": "n1", "source": "tencent", "company": "公司A",
         "jd_clean": "Skills: python kubernetes", "first_seen_at": AS_OF, "last_seen_at": AS_OF},
        {"job_id": "n2", "source": "tencent", "company": "公司A",
         "jd_clean": "Skills: Python, k8s", "first_seen_at": AS_OF, "last_seen_at": AS_OF},
        {"job_id": "n3", "source": "tencent", "company": "公司A",
         "jd_clean": "Skills: python", "first_seen_at": AS_OF, "last_seen_at": AS_OF},
        {"job_id": "o1", "source": "kuaishou", "company": "公司B",
         "jd_clean": "Skills: python", "first_seen_at": OLD, "last_seen_at": OLD},
    ]
    jobs_path = tmp_path / "jobs.jsonl"
    jobs_path.write_text("\n".join(json.dumps(j, ensure_ascii=False) for j in jobs),
                         encoding="utf-8")
    state_path = tmp_path / "job_freshness.json"
    state_path.write_text(json.dumps(
        {"version": 1, "updated_at": "", "jobs": {"o1": {"active": False, "source": "kuaishou"}}},
        ensure_ascii=False), encoding="utf-8")
    taxonomy = tmp_path / "taxonomy.yaml"
    taxonomy.write_text(TAXONOMY_YAML, encoding="utf-8")
    out = tmp_path / "weekly_pulse.md"

    argv = ["--jobs", str(jobs_path), "--state", str(state_path),
            "--taxonomy", str(taxonomy), "--out", str(out)]
    assert main(argv) == 0
    first = out.read_bytes()
    assert main(argv) == 0
    assert out.read_bytes() == first

    text = first.decode("utf-8")
    assert text.splitlines()[0].startswith(f"<!-- weekly_pulse · as_of={AS_OF}")
    assert "Kubernetes (`ENGINEERING.K8S`)" in text     # 技能名/词表来自 RuleBaselineExtractor
    assert "**3** 条（75.0%）" in text                  # 4 条里 3 条是近 7 天新增
    assert "\r\n" not in text


@pytest.mark.slow
def test_repo_docs_weekly_pulse_is_up_to_date(tmp_path):
    """docs/weekly_pulse.md 必须与全语料重跑结果逐字节一致（防止报告陈旧）。"""
    out = tmp_path / "weekly_pulse.md"
    assert main(["--out", str(out)]) == 0
    committed = (ROOT_REPO / "docs" / "weekly_pulse.md").read_text(encoding="utf-8")
    assert out.read_text(encoding="utf-8") == committed
