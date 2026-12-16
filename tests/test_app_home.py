"""首屏「技能图谱」的 UI 回归 + 「首屏不加载 sklearn 引擎」的锁。

为什么单独成一个文件：`test_app.py` 里的用例会切页、点按钮，而首屏一次渲染要读
14MB 语料并跑规则抽取（冷缓存几十秒）；把首屏的模块断言集中放在这里，共用一次渲染。
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.skillkb.loader import Taxonomy

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "app" / "app.py"
TAXONOMY = ROOT / "data" / "kb" / "skill_taxonomy.yaml"

# v1.11.0 补进词表的移动端技能族 7 条（首屏「新技能速览」固定展示这 7 个）
MOBILE_SKILL_NAMES = ("Swift", "Kotlin", "Objective-C", "iOS", "Android", "Flutter", "React Native")

KPI_LABELS = ("JD 数量", "覆盖公司", "数据来源", "技能种类", "学习资源")


class _EnginePoison(types.ModuleType):
    """占位模块：谁 import 到 src.matcher.tfidf_matcher，就说明首屏走了 load_engine()。

    load_engine() → _load_engine_cached() 里会 `from src.matcher.tfidf_matcher import
    TfidfMatcher`，而该模块 import sklearn（冷启动 1.5–4.5s）。首屏「技能图谱」用不到
    TF-IDF，把模块毒化后一旦被调用就抛 AssertionError，AppTest 会记进 at.exception。
    """

    def __getattr__(self, name: str):
        # import 机制会探测 __spec__ 之类的双下划线属性，这些要保持正常语义
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        raise AssertionError(
            f"首屏不应加载 TF-IDF 引擎（请求了 {name}）：load_engine() 会 import sklearn"
        )


def _poison_engine(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "src.matcher.tfidf_matcher",
                        _EnginePoison("src.matcher.tfidf_matcher"))


def _top_skills_spec(at) -> dict | None:
    """从 vega_lite 元素里找出 Top 20 技能条形图（y 轴字段是「技能」）。"""
    for chart in at.get("vega_lite_chart"):
        spec = json.loads(chart.spec)
        layers = spec.get("layer") or [spec]
        if any(layer.get("encoding", {}).get("y", {}).get("field") == "技能" for layer in layers):
            return spec
    return None


def _layer_by_mark(spec: dict, mark_type: str) -> dict:
    for layer in spec.get("layer") or [spec]:
        mark = layer.get("mark") or {}
        if (mark.get("type") if isinstance(mark, dict) else mark) == mark_type:
            return layer
    return {}


def _frame_with_columns(at, required) -> object | None:
    """找出含有指定列的 dataframe（列名用来区分首页的几张表）。"""
    for df in at.dataframe:
        value = df.value
        if set(required) <= set(getattr(value, "columns", [])):
            return value
    return None


def test_home_page_sections(monkeypatch):
    """首屏一次渲染：Hero / 三步上手 / KPI / Top20 横向条形 / 新技能速览 / 技能查询都在。

    同时锁死「首屏不调用 load_engine()」：毒化 src.matcher.tfidf_matcher 后仍必须无异常。
    """
    _poison_engine(monkeypatch)

    at = AppTest.from_file(str(APP), default_timeout=240)
    at.run()
    assert not at.exception, f"app exceptions: {at.exception}"

    markdowns = [m.value for m in at.markdown]
    subheaders = [s.value for s in at.subheader]
    captions = [c.value for c in at.caption]
    metrics = {m.label: m.value for m in at.metric}

    # Hero + 三步上手
    assert any("AI 岗位技能图谱" in m for m in markdowns), "首屏应有 Hero"
    for step in ("① 看图谱", "② 查技能", "③ 做诊断"):
        assert any(step in m for m in markdowns), f"三步上手缺少「{step}」"

    # KPI 行：JD / 公司 / 来源 / 技能 / 学习资源
    for label in KPI_LABELS:
        assert label in metrics, f"KPI 行缺少「{label}」，实际：{list(metrics)}"
    assert int(metrics["JD 数量"]) > 0
    assert int(metrics["学习资源"]) > 0, "学习资源数应来自 data/kb/learning_resources.yaml"
    assert any("学习资源库覆盖" in c for c in captions)

    # Top 20 高频技能：横向条形（y=技能，sort=-x）+ 百分比标签
    assert any("高频技能 Top 20" in s for s in subheaders)
    spec = _top_skills_spec(at)
    assert spec is not None, "Top 20 应渲染为 altair 横向条形图"
    bar = _layer_by_mark(spec, "bar")
    assert bar, f"Top 20 应有 bar 图层：{spec}"
    enc = bar["encoding"]
    assert enc["y"]["type"] == "nominal" and enc["y"]["sort"] == "-x", "应是按降序排列的横向条形"
    assert enc["x"]["type"] == "quantitative" and enc["x"]["field"] == "需求占比"
    text_layer = _layer_by_mark(spec, "text")
    assert text_layer.get("encoding", {}).get("text", {}).get("format") == ".1f", "条形末端应有百分比"
    assert any("最抢手" in c for c in captions)

    # 新技能速览：移动端 7 项
    assert any("新技能速览" in s for s in subheaders)
    new_df = _frame_with_columns(at, ("技能", "类别", "提及 JD 数", "需求占比"))
    assert new_df is not None, "「新技能速览」应有表格"
    assert set(MOBILE_SKILL_NAMES) <= set(new_df["技能"]), f"缺少移动端技能：{list(new_df['技能'])}"

    # 技能查询：选技能 → 需求占比 / 类别 / Top 5 公司
    assert any("技能查询" in s for s in subheaders)
    query_box = next((s for s in at.selectbox if s.label == "选择一个技能"), None)
    assert query_box is not None, "技能查询应有技能下拉框"
    assert len(list(query_box.options)) > 0
    for label in ("需求占比", "提及 JD 数", "技能类别"):
        assert label in metrics, f"技能查询缺少指标「{label}」"
    assert any("Top 5 在招公司" in m for m in markdowns)

    # 保留：公司筛选 / 类别分布 / 公司 × Top 12 / 共现网络
    assert any("筛选公司" in s.label for s in at.selectbox)
    assert any("技能类别分布" in s for s in subheaders)
    assert any("公司 × Top 12 技能" in s for s in subheaders)
    assert any(c.label == "显示技能共现网络" for c in at.checkbox)


def test_home_page_skill_query_switches_skill(monkeypatch):
    """在「技能查询」里换一个技能：不报错，占比与「提及 JD 数 / JD 总数」自洽，Top5 降序。"""
    _poison_engine(monkeypatch)

    at = AppTest.from_file(str(APP), default_timeout=240)
    at.run()
    assert not at.exception, f"app exceptions: {at.exception}"

    query_box = next(s for s in at.selectbox if s.label == "选择一个技能")
    labels = list(query_box.options)
    if len(labels) < 2:
        pytest.skip("语料里只抽到一个技能，跳过切换测试")
    # 下拉框取值是 skill_id、展示文案由 format_func 生成；AppTest 的 select_index 会把
    # 展示文案当原始值传进去，所以这里按展示文案反查 skill_id 再 set_value（换到占比最低的那个）。
    format_skill = query_box.format_func
    taxonomy = Taxonomy(str(TAXONOMY))
    target_id = next((sk.id for sk in taxonomy.all_skills() if format_skill(sk.id) == labels[-1]), None)
    assert target_id is not None, f"应能从展示文案反查到 skill_id：{labels[-1]}"
    query_box.set_value(target_id).run()
    assert not at.exception, f"app exceptions: {at.exception}"

    metrics = {m.label: m.value for m in at.metric}
    total = int(metrics["JD 数量"])
    hits = int(metrics["提及 JD 数"])
    assert hits >= 1, "下拉框里只会有语料中出现过的技能"
    assert metrics["需求占比"] == f"{100 * hits / total:.1f}%", "占比应与提及 JD 数一致"
    assert metrics["技能类别"], "应展示所选技能的类别"

    company_frame = _frame_with_columns(at, ("公司", "提及 JD 数", "该公司 JD 数", "提及占比"))
    assert company_frame is not None, "技能查询应给出 Top 5 在招公司"
    assert 1 <= len(company_frame) <= 5
    assert company_frame["提及占比"].is_monotonic_decreasing


def test_graph_page_handles_empty_corpus(monkeypatch):
    """空语料不崩：只给 Hero + 三步上手 + 一条数据缺失提示，且同样不碰 load_engine()。"""
    _poison_engine(monkeypatch)
    import src.app.app as app  # 导入即执行 main()（bare 模式只告警），新首屏同样不能炸

    taxonomy, _rule = app.load_core()
    app.page_graph(taxonomy, [])
