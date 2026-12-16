"""`scripts/crawler_health.py`（16 源只读存活探测）的回归。

覆盖三块：

1. **静态探针表**：16 个源与 `src/crawler/*.py` 一一对应；URL 常量仍能在 crawler 源码里
   找到出处（只读文本，**不 import crawler** —— `huawei.py` 在模块级建 `requests.Session()`）。
2. **6 种状态分类**：OK / EMPTY / HTTP_ERROR / PARSE_ERROR / TIMEOUT / SKIPPED，
   外加 HTTP_ERROR 的三种成因（非 200、ConnectionError、业务码不符）。
3. **输出纪律**：报告里只有 header 名（无 header 真实值）、响应正文 ≤120 字符、
   CSRF token 这类响应体不落盘、邮件默认 dry-run。

所有用例都不联网：autouse fixture 把 `requests.request` 与 `smtplib.SMTP` 换成直接炸的实现，
需要响应的用例再用 mock 覆盖。
"""
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import requests

from scripts import crawler_health as ch

ROOT = Path(__file__).resolve().parents[1]
CRAWLER_DIR = ROOT / "src" / "crawler"
_NO_JSON = object()


class FakeResponse:
    """最小响应对象：status_code / text / json()（不给 payload 就抛 JSONDecodeError）。"""

    def __init__(self, status_code=200, text="", payload=_NO_JSON):
        self.status_code = status_code
        self.text = text
        self._payload = payload

    def json(self):
        if self._payload is _NO_JSON:
            raise requests.exceptions.JSONDecodeError("Expecting value", self.text or "", 0)
        return self._payload


# 每个 json 探针「正常」时该长什么样（抄自各 crawler 的解析逻辑）
_OK_PAYLOADS = {
    "bilibili": {"code": 0, "data": "csrf-token-abc"},
    "didi": {"meta": {"code": 0, "message": ""}, "data": {"items": [{"id": "d1"}]}},
    "huawei": {"data": {"result": [{"jobId": "hw1"}]}},
    "huawei_campus": {"data": {"result": [{"jobId": "hwc1"}]}},
    "meituan": {"status": 1, "data": {"list": [{"id": "mt1"}]}},
    "meituan_campus": {"status": 1, "data": {"list": [{"id": "mc1"}]}},
    "tencent": {"Code": 200, "Data": {"Posts": [{"PostId": "tx1"}]}},
    "xiaohongshu": {"data": {"list": [{"id": "xhs1"}]}},
    "xiaomi": {"data": {"list": [{"jobId": "mi1"}]}},
}
_LONG_HTML = "<html><body>" + "招聘" * 200 + "</body></html>"


def _spec_by_url(url):
    return next(spec for spec in ch.REGISTRY.values() if spec.url == url)


def _ok_response(url):
    """按 URL 返回「像正常响应」的假响应。"""
    spec = _spec_by_url(url)
    if spec.kind == "html":
        return FakeResponse(200, text=_LONG_HTML)
    payload = _OK_PAYLOADS[spec.source]
    return FakeResponse(200, text=json.dumps(payload, ensure_ascii=False), payload=payload)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """硬闸门：任何真实网络 / SMTP 调用都算测试失败（用例里再按需覆盖成假实现）。"""
    def _boom(*args, **kwargs):
        raise AssertionError("测试禁止联网：应由 mock 提供响应")
    monkeypatch.setattr(ch.requests, "request", _boom)
    monkeypatch.setattr(ch.smtplib, "SMTP", _boom)


@pytest.fixture
def fake_request(monkeypatch):
    """装一个可控的 `requests.request`：返回指定响应或抛指定异常，并记录调用参数。"""
    def install(response=None, exc=None):
        calls = []

        def _request(method, url, **kwargs):
            calls.append({"method": method, "url": url, **kwargs})
            if exc is not None:
                raise exc
            return response
        monkeypatch.setattr(ch.requests, "request", _request)
        return calls
    return install


@pytest.fixture
def dispatch_request(monkeypatch):
    """按 URL 分发的假 `requests.request`（跑全量 16 源时用）。"""
    def install(handler):
        calls = []

        def _request(method, url, **kwargs):
            calls.append({"method": method, "url": url, **kwargs})
            return handler(url, kwargs)
        monkeypatch.setattr(ch.requests, "request", _request)
        return calls
    return install


# === 1. 静态探针表 ============================================================

def test_registry_is_static_table_for_16_sources():
    modules = {p.stem for p in CRAWLER_DIR.glob("*.py")} - {"__init__", "util"}
    assert len(ch.REGISTRY) == 16
    assert set(ch.REGISTRY) == modules, "探针表必须与 src/crawler/*.py 一一对应"

    table = ch.probe_table()
    assert set(table) == set(ch.REGISTRY)
    for source, (method, url, headers, body) in table.items():
        assert isinstance(headers, dict) and headers, f"{source}: 请求头不能为空"
        assert method in (None, "GET", "POST"), f"{source}: method 异常"
        assert body is None or isinstance(body, dict), f"{source}: body 只能是 dict 或 None"
        if method is None:
            assert ch.REGISTRY[source].skip_reason, f"{source}: 跳过必须写明原因"
        else:
            assert url.startswith("https://"), f"{source}: 探针必须是 https"


def test_registry_urls_still_match_crawler_sources():
    """接口常量漂移检查：探针 URL 的 host 与路径末段必须还在 crawler 源码里。"""
    blob = "\n".join(p.read_text(encoding="utf-8") for p in CRAWLER_DIR.glob("*.py"))
    for name, spec in ch.REGISTRY.items():
        parts = urlsplit(spec.url)
        assert parts.netloc in blob, f"{name}: host {parts.netloc} 找不到出处"
        leaf = parts.path.rstrip("/").rsplit("/", 1)[-1]
        if leaf:
            assert leaf in blob, f"{name}: 路径末段 {leaf} 找不到出处"


def test_probe_timeout_is_ten_seconds():
    assert ch.PROBE_TIMEOUT == 10.0
    assert ch.SNIPPET_MAX == 120


# === 2. 状态分类 ==============================================================

def test_probe_ok_counts_items_and_sends_static_probe(fake_request):
    calls = fake_request(FakeResponse(
        200, text=json.dumps(_OK_PAYLOADS["didi"]), payload=_OK_PAYLOADS["didi"]))
    row = ch.probe("didi")

    assert row["status"] == ch.STATUS_OK and row["reason"] == ""
    assert row["items"] == 1 and row["http_status"] == 200
    assert isinstance(row["elapsed_ms"], int)
    call = calls[0]
    assert call["method"] == "GET"
    assert call["url"].startswith("https://talent.didiglobal.com/")
    assert call["timeout"] == ch.PROBE_TIMEOUT
    assert set(call["headers"]) == set(ch.REGISTRY["didi"].header_names)
    assert "json" not in call, "GET 探针不应带请求体"


def test_probe_post_passes_static_body(fake_request):
    calls = fake_request(FakeResponse(
        200, text=json.dumps(_OK_PAYLOADS["meituan"]), payload=_OK_PAYLOADS["meituan"]))
    row = ch.probe("meituan")

    assert row["status"] == ch.STATUS_OK and row["items"] == 1
    call = calls[0]
    assert call["method"] == "POST"
    assert call["json"] == ch.REGISTRY["meituan"].body
    assert call["json"]["page"]["pageNo"] == 1


def test_probe_empty_when_api_returns_no_items(fake_request):
    payload = {"meta": {"code": 0, "message": ""}, "data": {"items": [], "total": 0}}
    fake_request(FakeResponse(200, text=json.dumps(payload), payload=payload))
    row = ch.probe("didi")

    assert row["status"] == ch.STATUS_EMPTY
    assert row["reason"] == ch.REASON_EMPTY
    assert row["items"] == 0


def test_probe_empty_when_items_path_is_gone(fake_request):
    payload = {"data": {"rows": [1, 2, 3]}}          # 接口改版：list → rows
    fake_request(FakeResponse(200, text=json.dumps(payload), payload=payload))
    row = ch.probe("xiaomi")

    assert row["status"] == ch.STATUS_EMPTY
    assert row["reason"] == ch.REASON_NO_PATH
    assert "data.list" in row["detail"]


def test_probe_http_error_on_non_200_and_truncates_body(fake_request):
    fake_request(FakeResponse(403, text="forbidden " * 200))
    row = ch.probe("xiaomi")

    assert row["status"] == ch.STATUS_HTTP_ERROR
    assert row["reason"] == ch.REASON_HTTP_STATUS
    assert row["http_status"] == 403
    assert row["detail"] == "HTTP 403"
    assert len(row["snippet"]) <= ch.SNIPPET_MAX


@pytest.mark.parametrize("exc, status, reason", [
    (requests.exceptions.ConnectTimeout("connect timeout"), ch.STATUS_TIMEOUT, ch.REASON_TIMEOUT),
    (requests.exceptions.ReadTimeout("read timeout"), ch.STATUS_TIMEOUT, ch.REASON_TIMEOUT),
    (requests.exceptions.ConnectionError("dns failure"),
     ch.STATUS_HTTP_ERROR, ch.REASON_CONNECTION),
    (requests.exceptions.TooManyRedirects("redirect loop"),
     ch.STATUS_HTTP_ERROR, ch.REASON_REQUEST),
])
def test_probe_request_exceptions_are_classified(fake_request, exc, status, reason):
    fake_request(exc=exc)
    row = ch.probe("tencent")

    assert row["status"] == status and row["reason"] == reason
    assert row["http_status"] is None and row["items"] is None
    assert isinstance(row["elapsed_ms"], int)
    assert row["detail"], "异常分支必须留下可读的 detail"


def test_probe_parse_error_when_body_is_not_json(fake_request):
    fake_request(FakeResponse(200, text="<html>请开启 JavaScript</html>"))
    row = ch.probe("xiaohongshu")

    assert row["status"] == ch.STATUS_PARSE_ERROR
    assert row["reason"] == ch.REASON_JSON
    assert "JSONDecodeError" in row["detail"]
    assert len(row["snippet"]) <= ch.SNIPPET_MAX


def test_probe_api_gate_marks_http_error(fake_request):
    """HTTP 200 但业务码不符（didi 传 size=200 就是这种）不能算 OK/EMPTY。"""
    payload = {"meta": {"code": 10039, "message": "拦截返回"}, "data": None}
    fake_request(FakeResponse(200, text=json.dumps(payload, ensure_ascii=False), payload=payload))
    row = ch.probe("didi")

    assert row["status"] == ch.STATUS_HTTP_ERROR
    assert row["reason"] == ch.REASON_API_GATE
    assert "10039" in row["detail"]


def test_probe_skipped_sources_issue_no_request(fake_request):
    calls = fake_request(FakeResponse(200, text="{}", payload={}))

    row = ch.probe("kuaishou")
    assert row["status"] == ch.STATUS_SKIPPED and row["reason"] == ch.REASON_SKIP
    assert row["http_status"] is None and row["elapsed_ms"] is None
    assert calls == [], "SKIPPED 的源不得发起任何请求"

    unknown = ch.probe("阿里")
    assert unknown["status"] == ch.STATUS_SKIPPED and unknown["reason"] == ch.REASON_UNKNOWN


@pytest.mark.parametrize("text, status", [
    (_LONG_HTML, ch.STATUS_OK),
    ("<html>请完成验证</html>", ch.STATUS_EMPTY),
])
def test_html_probe_judges_by_page_length(fake_request, text, status):
    fake_request(FakeResponse(200, text=text))
    row = ch.probe("bytedance")

    assert row["status"] == status
    assert row["items"] is None, "html 探针不数条目"


# === 3. 报告结构与输出纪律 ====================================================

def test_run_probes_all_16_sources(dispatch_request):
    calls = dispatch_request(lambda url, kwargs: _ok_response(url))
    report = ch.run()

    assert report["total"] == 16
    assert report["counts"][ch.STATUS_OK] == 15, "15 个可探源应全部 OK"
    assert report["counts"][ch.STATUS_SKIPPED] == 1, "快手需签名 → SKIPPED"
    assert report["healthy"] is True and report["failing"] == []
    assert len(calls) == 15, "SKIPPED 的源不发请求"
    assert report["params"]["timeout_seconds"] == ch.PROBE_TIMEOUT
    assert report["params"]["registry_size"] == 16


def test_json_report_structure(dispatch_request):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    payload = json.loads(json.dumps(ch.run(), ensure_ascii=False))

    assert set(payload) == {"generated_at", "params", "total", "counts", "failing",
                            "healthy", "sources"}
    assert set(payload["counts"]) == set(ch.STATUSES)
    assert sum(payload["counts"].values()) == payload["total"] == len(payload["sources"])
    assert payload["generated_at"].endswith("+00:00")

    row = payload["sources"][0]
    assert set(row) == {"source", "crawler", "status", "reason", "detail", "method", "url",
                        "header_names", "body", "http_status", "items", "elapsed_ms",
                        "snippet", "note"}
    assert "headers" not in row, "只允许出现 header 名"
    assert all(isinstance(name, str) and name for name in row["header_names"])


def test_report_never_leaks_header_values(dispatch_request):
    """约束：报告里只有 header 名。站点根的 Referer/Origin 与展示 URL 同前缀，不算泄露。"""
    dispatch_request(lambda url, kwargs: _ok_response(url))
    report = ch.run()
    blob = json.dumps(report, ensure_ascii=False) + ch.render(report)

    for spec in ch.REGISTRY.values():
        shown = ch._display_url(spec.url)
        for name, value in spec.headers:
            if not value or len(value) < 8 or shown.startswith(value):
                continue
            assert value not in blob, f"报告里出现了请求头 {name} 的真实值"
    for row in report["sources"]:
        assert len(row["snippet"]) <= ch.SNIPPET_MAX
        assert "?" not in row["url"], "展示 URL 必须去掉 query"


def test_sensitive_probe_drops_csrf_token(fake_request):
    token = "csrf-token-abc123"
    fake_request(FakeResponse(200, text=json.dumps({"code": 0, "data": token}),
                              payload={"code": 0, "data": token}))
    row = ch.probe("bilibili")

    assert row["status"] == ch.STATUS_OK and row["items"] == 1
    assert row["snippet"] == "", "令牌类响应体不落盘"
    assert token not in json.dumps(row, ensure_ascii=False)


def test_connection_error_text_is_redacted(fake_request):
    """异常文本里常带 URL（含 query），必须把里面的 header 值抹掉。"""
    fake_request(exc=requests.exceptions.ConnectionError(
        "getJobPage?X-HW-ID=app_000000035886 连接失败"))
    row = ch.probe("huawei")

    assert row["status"] == ch.STATUS_HTTP_ERROR and row["reason"] == ch.REASON_CONNECTION
    assert "app_000000035886" not in row["detail"] and "***" in row["detail"]
    assert row["url"] == ("https://apigw-dgg-b0.huawei.com/api/apig/channelhw/"
                          "recruitmentPosition/pub/getJobPage")


def test_render_markdown_lists_every_source(dispatch_request):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    report = ch.run()
    text = ch.render(report)

    assert text.startswith("# 爬虫存活探测")
    assert "| 来源 | 状态 |" in text
    assert "SKIPPED 1" in text and "OK 15" in text
    for name in ch.REGISTRY:
        assert f"### {name} — " in text
    assert text.endswith("\n")


def test_strict_flag_controls_exit_code(dispatch_request):
    dispatch_request(lambda url, kwargs: FakeResponse(500, text="boom"))
    report = ch.run(only=["didi", "xiaomi"])

    assert report["counts"][ch.STATUS_HTTP_ERROR] == 2
    assert set(report["failing"]) == {"didi", "xiaomi"}
    assert ch.exit_code(report) == 0                 # 默认不拦流水线
    assert ch.exit_code(report, strict=True) == 1    # --strict 才当闸门


def test_run_rejects_unknown_source():
    with pytest.raises(ValueError, match="未知来源"):
        ch.run(only=["不存在的源"])


# === 4. CLI：--json / --write ================================================

def test_cli_writes_json_and_markdown(dispatch_request, tmp_path, capsys):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    json_path = tmp_path / "health.json"
    md_path = tmp_path / "docs" / "crawler_health.md"

    rc = ch.main(["--only", "didi", "--only", "bytedance",
                  "--json", str(json_path), "--write", str(md_path)])

    assert rc == 0
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert {row["source"] for row in data["sources"]} == {"didi", "bytedance"}
    assert data["counts"][ch.STATUS_OK] == 2
    assert md_path.read_text(encoding="utf-8").startswith("# 爬虫存活探测")
    out = capsys.readouterr().out
    assert "JSON：" in out and "Markdown 报告：" in out


def test_cli_json_dash_prints_stdout(dispatch_request, capsys):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    rc = ch.main(["--only", "didi", "--json", "-"])

    assert rc == 0
    out = capsys.readouterr().out
    payload = json.loads(out[out.rindex("\n{") + 1:])
    assert payload["total"] == 1
    assert payload["sources"][0]["source"] == "didi"


def test_run_honours_skip_filter(dispatch_request):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    report = ch.run(only=["didi", "xiaomi"], skip=["xiaomi"])

    assert [row["source"] for row in report["sources"]] == ["didi"]


# === 5. 邮件：默认 dry-run ===================================================

def test_email_defaults_to_dry_run(dispatch_request, monkeypatch, capsys):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "MAIL_TO", "SMTP_TO"):
        monkeypatch.delenv(key, raising=False)
    sent = []
    monkeypatch.setattr(ch, "_smtp_send", lambda message, settings: sent.append(message))

    rc = ch.main(["--only", "didi", "--email"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "DRY-RUN" in out
    assert "Subject: [crawler_health]" in out
    assert sent == [], "默认不得真发"

    # 没设 SMTP_HOST 时，即使显式 --send 也只能 dry-run
    assert ch.main(["--only", "didi", "--email", "--send"]) == 0
    assert "DRY-RUN" in capsys.readouterr().out
    assert sent == []


def test_deliver_only_sends_with_host_and_flag(monkeypatch):
    settings = ch.smtp_settings(env={"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "2525",
                                     "SMTP_USER": "bot@example.com",
                                     "SMTP_PASSWORD": "s3cr3t",
                                     "MAIL_TO": "a@example.com; b@example.com"})
    assert settings["host"] == "smtp.example.com" and settings["port"] == 2525
    assert settings["to"] == ["a@example.com", "b@example.com"]

    message = {"subject": "s", "body": "b"}
    sent = []
    monkeypatch.setattr(ch, "_smtp_send", lambda m, s: sent.append(s))

    assert ch.deliver(message, settings) == "DRY-RUN"
    assert ch.deliver(message, {**settings, "host": ""}, send=True) == "DRY-RUN"
    assert sent == []
    assert ch.deliver(message, settings, send=True) == "SENT"
    assert len(sent) == 1
    assert "s3cr3t" not in ch.email_text(message, settings), "dry-run 文本不得含密码"

    def _boom(m, s):
        raise OSError("smtp down")

    monkeypatch.setattr(ch, "_smtp_send", _boom)
    assert ch.deliver(message, settings, send=True).startswith("FAILED: OSError")


def test_cli_send_with_smtp_host_uses_sender(dispatch_request, monkeypatch, capsys):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("MAIL_TO", "ops@example.com")
    monkeypatch.setenv("SMTP_FROM", "bot@example.com")
    sent = []
    monkeypatch.setattr(ch, "_smtp_send", lambda message, settings: sent.append(settings))

    rc = ch.main(["--only", "didi", "--email", "--send"])

    assert rc == 0
    assert len(sent) == 1 and sent[0]["to"] == ["ops@example.com"]
    assert "邮件：SENT" in capsys.readouterr().out


def test_build_email_reuses_markdown_report(dispatch_request):
    dispatch_request(lambda url, kwargs: _ok_response(url))
    report = ch.run(only=["didi"])
    message = ch.build_email(report)

    assert message["subject"].startswith("[crawler_health] 正常 ")
    assert "OK 1/1" in message["subject"]
    assert ch.render(report) in message["body"]

