"""16 个爬虫来源的只读存活探测（不写库、不改数据、不发非只读请求）。

为什么需要它 —— `scripts/source_health.py` 只看「已经抓下来的语料」，站点改版 /
接口下线 / 网关开始拦人时，语料只是慢慢变旧，看不出「今天还能不能抓」。本脚本给每个
`src/crawler/*.py` 发一次最小只读请求（默认 10s 超时），把结果归到 6 个状态：

    OK            200 + 响应里拿到 ≥1 条数据（html 探测：页面长度像正常页面）
    EMPTY         200 + 解析成功但没有数据（接口改版 / 参数变了 / 无岗位）
    HTTP_ERROR    非 200、连接失败、网关业务码不符（reason 区分 http_status / connection_error / api_gate）
    PARSE_ERROR   200 但响应不是 JSON（JSONDecodeError）
    TIMEOUT       请求超时
    SKIPPED       静态探针不复现（如快手需要 HMAC 签名，密钥留在 crawler 里不外带）

设计约束（改这个脚本前先读）：

1. **静态注册表**：`REGISTRY` 里只有常量 `source -> (method, url, headers, body)`，
   不 import 任何 crawler 模块 —— `huawei.py` / `xiaomi.py` 在模块级就建
   `requests.Session()`，import 即产生副作用，import 就等于把爬虫逻辑跑起来。
   `probe_table()` 给出裸的 4 元组视图，便于对照 crawler 常量做漂移检查。
2. **不输出请求头真实值**：报告里只有 header 名（`header_names`）；URL 去掉 query
   与 fragment 再展示（华为把 appid 放在 query 里）；错误文本里出现的 header 值会被打码。
3. **响应正文最多留 120 字符**（`SNIPPET_MAX`）；bilibili 的 CSRF token 响应体干脆不落盘。
4. **邮件默认 dry-run**：只有 `SMTP_HOST` 有值且显式 `--send` 才真发，否则只打印
   `DRY-RUN` + 将发送的文本。

用法：

    python scripts/crawler_health.py                                  # 探测 16 个源
    python scripts/crawler_health.py --only didi --only tencent        # 只探子集
    python scripts/crawler_health.py --json health.json               # 结果存 JSON
    python scripts/crawler_health.py --json -                          # JSON 打到标准输出
    python scripts/crawler_health.py --write docs/crawler_health.md    # 写 Markdown 报告
    python scripts/crawler_health.py --email                           # 邮件文本（dry-run）
    SMTP_HOST=smtp.example.com MAIL_TO=me@example.com \\
        python scripts/crawler_health.py --email --send                # 真发

退出码：默认 0；加 `--strict` 时有 TIMEOUT / HTTP_ERROR / PARSE_ERROR 即返回 1。
"""
from __future__ import annotations

import argparse
import json
import os
import smtplib
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROBE_TIMEOUT = 10.0        # 单源超时（秒）
SNIPPET_MAX = 120           # 报告里响应正文的最大字符数
MIN_HTML_CHARS = 200        # html 探针：页面短于此长度视为空页/被拦
DEFAULT_REPORT = ROOT / "docs" / "crawler_health.md"

STATUS_OK = "OK"
STATUS_EMPTY = "EMPTY"
STATUS_HTTP_ERROR = "HTTP_ERROR"
STATUS_PARSE_ERROR = "PARSE_ERROR"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_SKIPPED = "SKIPPED"
STATUSES = (STATUS_OK, STATUS_EMPTY, STATUS_HTTP_ERROR, STATUS_PARSE_ERROR,
            STATUS_TIMEOUT, STATUS_SKIPPED)
HARD_FAILURES = (STATUS_HTTP_ERROR, STATUS_PARSE_ERROR, STATUS_TIMEOUT)

# reason：比 status 细一档，让 HTTP_ERROR 里的三种成因可区分
REASON_HTTP_STATUS = "http_status"        # 非 200
REASON_CONNECTION = "connection_error"    # DNS / 拒绝连接 / TLS
REASON_REQUEST = "request_error"          # 其它 requests 异常
REASON_API_GATE = "api_gate"              # 200 但业务码不符（如 didi meta.code != 0）
REASON_JSON = "json_decode_error"         # 200 但不是 JSON
REASON_EMPTY = "empty_payload"            # 200 + 解析成功但没数据
REASON_NO_PATH = "items_path_missing"     # 响应里找不到 items 路径（接口改版）
REASON_TIMEOUT = "timeout"
REASON_SKIP = "not_probeable"             # 静态探针不复现（需签名等）
REASON_UNKNOWN = "unknown_source"

_MISSING = object()
_UA_CHROME = ("User-Agent",
              "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
_UA_IPHONE = ("User-Agent",
              "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
              "Mobile/15E148 Safari/604.1")
_ACCEPT_JSON = ("Accept", "application/json, text/plain, */*")
_JSON_CT = ("Content-Type", "application/json")


@dataclass(frozen=True)
class ProbeSpec:
    """探针表的一行：`(method, url, headers, body)` + 判定所需的静态元数据。

    `method is None` 表示「静态探针不复现」，报告里记 SKIPPED（原因见 skip_reason）。
    """

    source: str
    method: str | None
    url: str
    headers: tuple[tuple[str, str], ...] = ()
    body: dict | None = None
    crawler: str = ""                       # 常量出处：src/crawler/<crawler>.py
    kind: str = "json"                      # json | html
    items_path: tuple[str, ...] = ()        # 条目计数路径，如 ("data", "items")
    gate: tuple[tuple[str, ...], object] | None = None   # 业务码闸门 (路径, 期望值)
    sensitive: bool = False                 # 响应体含令牌 → 片段不落盘
    skip_reason: str = ""
    note: str = ""

    @property
    def header_names(self) -> list[str]:
        """只暴露 header 名（报告里绝不允许出现 header 的真实值）。"""
        return [name for name, _ in self.headers]

    def probe_tuple(self) -> tuple:
        """裸探针元组：(method, url, headers, body)。"""
        return (self.method, self.url, dict(self.headers), self.body)


# === 静态探针注册表：source -> (method, url, headers, body) ===================
# 常量抄自各 crawler 的模块级定义（crawler 字段标注出处），**不 import 它们**。
# 站点接口改版时，只需改这里的一行 url/body，再去 crawler 里同步。
_SPECS: tuple[ProbeSpec, ...] = (
    ProbeSpec(
        source="bilibili", method="GET",
        url="https://jobs.bilibili.com/api/auth/v1/csrf/token",
        headers=(_UA_CHROME, ("Referer", "https://jobs.bilibili.com/social/position"),
                 ("Origin", "https://jobs.bilibili.com"), _ACCEPT_JSON,
                 ("X-AppKey", "ops.ehr-api.auth"), ("X-UserType", "2")),
        crawler="bilibili", items_path=("data",), sensitive=True,
        note="只用取 CSRF token 的 GET（positionList 缺 X-CSRF 会被判非法）；"
             "响应体就是 token，故不落任何片段",
    ),
    ProbeSpec(
        source="bytedance", method="GET",
        url="https://jobs.bytedance.com/experienced/position?keywords=AI",
        headers=(_UA_CHROME,), crawler="bytedance", kind="html",
        note="爬虫走 Playwright 拦 /api/v1/search/job/posts，静态探针只验页面可访问",
    ),
    ProbeSpec(
        source="deepseek", method="GET", url="https://talent.deepseek.com/",
        headers=(_UA_CHROME,), crawler="deepseek", kind="html",
        note="Moka 接口被 necromancer 加密，爬虫用 Playwright 渲染；探针只验首页 200",
    ),
    ProbeSpec(
        source="didi", method="GET",
        url="https://talent.didiglobal.com/recruit-portal-service/api/job/front/list?page=1&size=100",
        headers=(_UA_CHROME, ("Referer", "https://talent.didiglobal.com/social"), _ACCEPT_JSON),
        crawler="didi", items_path=("data", "items"), gate=(("meta", "code"), 0),
        note="size 上限 100，传 200 时 HTTP 仍 200 但 meta.code=10039，故校验业务码",
    ),
    ProbeSpec(
        source="huawei", method="POST",
        url="https://apigw-dgg-b0.huawei.com/api/apig/channelhw/recruitmentPosition/pub/getJobPage"
            "?X-HW-ID=app_000000035886",
        headers=(("x-hw-id", "app_000000035886"), ("x-jalor-tenantalias", "hcm"),
                 ("x-referer", "https://career.huawei.com/cn"), ("x-alb-gray", "prod"),
                 ("x-language", "zh_CN"), _JSON_CT, ("Origin", "https://career.huawei.com"),
                 ("Referer", "https://career.huawei.com/"), _UA_CHROME),
        body={"curPage": 1, "pageSize": 10, "jobType": "SR"}, crawler="huawei",
        items_path=("data", "result"),
        note="jobType=SR 社招；报告展示的 URL 已去 query（appid 在 query 里）",
    ),
    ProbeSpec(
        source="huawei_campus", method="POST",
        url="https://apigw-dgg-b0.huawei.com/api/apig/channelhw/recruitmentPosition/pub/getJobPage"
            "?X-HW-ID=app_000000035886",
        headers=(("x-hw-id", "app_000000035886"), ("x-jalor-tenantalias", "hcm"),
                 ("x-referer", "https://career.huawei.com/cn"), ("x-alb-gray", "prod"),
                 ("x-language", "zh_CN"), _JSON_CT, ("Origin", "https://career.huawei.com"),
                 ("Referer", "https://career.huawei.com/"), _UA_CHROME),
        body={"curPage": 1, "pageSize": 10, "jobType": "CR"}, crawler="huawei_campus",
        items_path=("data", "result"),
        note="与 huawei 同一网关接口，只把 jobType 换成 CR（TR/1/2 会回落成社招全量）",
    ),
    ProbeSpec(
        source="huawei_51job", method="GET",
        url="https://we.51job.com/pc/search?jobArea=040000&keyword=%E5%8D%8E%E4%B8%BA&searchType=2",
        headers=(_UA_CHROME,), crawler="huawei_51job", kind="html",
        note="第三方平台（51job），爬虫拦 search-pc 接口；探针只验搜索页 200",
    ),
    ProbeSpec(
        source="kimi", method="GET", url="https://app.mokahr.com/apply/moonshot/148506",
        headers=(_UA_CHROME,), crawler="kimi", kind="html",
        note="爬虫 URL 带 #/jobs 片段，探针去掉 fragment（不会发给服务端）",
    ),
    ProbeSpec(
        source="kuaishou", method=None,
        url="https://zhaopin.kuaishou.cn/recruit/e/api/v1/open/positions/simple",
        headers=(_UA_CHROME, ("Referer", "https://zhaopin.kuaishou.cn/"), _ACCEPT_JSON),
        crawler="kuaishou", skip_reason=REASON_SKIP,
        note="接口要 HMAC-SHA256 签名（sign/signtimestamp），密钥在 crawler 里，"
             "按要求不复制到探针脚本 → 静态探针不复现，记 SKIPPED",
    ),
    ProbeSpec(
        source="meituan", method="POST",
        url="https://job.meituan.com/api/official/mobile/job/getJobList",
        headers=(_UA_IPHONE, ("Referer", "https://job.meituan.com/m/position"),
                 ("Origin", "https://job.meituan.com"), _ACCEPT_JSON, _JSON_CT),
        body={"page": {"pageSize": 200, "pageNo": 1}, "jobShareType": "1",
              "u_query_id": "0" * 32, "r_query_id": "17000000000000000000"},
        crawler="meituan", items_path=("data", "list"), gate=(("status",), 1),
        note="u_query_id/r_query_id 是「本次查询」token（非鉴权），静态探针用固定占位值",
    ),
    ProbeSpec(
        source="meituan_campus", method="POST",
        url="https://zhaopin.meituan.com/api/official/job/getJobList",
        headers=(_UA_CHROME, ("Referer", "https://zhaopin.meituan.com/web/campus"),
                 ("Origin", "https://zhaopin.meituan.com"), _ACCEPT_JSON, _JSON_CT),
        body={"page": {"pageNo": 1, "pageSize": 100}, "jobShareType": "1",
              "jobType": [{"code": "1", "subCode": []}],
              "u_query_id": "0" * 32, "r_query_id": "17000000000000000000"},
        crawler="meituan_campus", items_path=("data", "list"), gate=(("status",), 1),
        note="校招走 PC 版同一后端，靠 jobType=[{code:'1'}] 过滤（1=校招 / 2=实习）",
    ),
    ProbeSpec(
        source="minimax", method="GET", url="https://vrfi1sk8a0.jobs.feishu.cn/379481/",
        headers=(_UA_CHROME,), crawler="minimax", kind="html",
        note="飞书招聘平台，接口带签名，爬虫用 Playwright 拦截；探针只验首页 200",
    ),
    ProbeSpec(
        source="tencent", method="GET",
        url="https://careers.tencent.com/tencentcareer/api/post/Query"
            "?keyword=AI&pageIndex=1&pageSize=10",
        headers=(_UA_CHROME, _ACCEPT_JSON, ("Referer", "https://careers.tencent.com/")),
        crawler="tencent", items_path=("Data", "Posts"), gate=(("Code",), 200),
        note="爬虫按 Code==200 判定成功，探针沿用同一闸门",
    ),
    ProbeSpec(
        source="xiaohongshu", method="POST",
        url="https://job.xiaohongshu.com/websiterecruit/position/pageQueryPosition",
        headers=(_UA_CHROME, ("Referer", "https://job.xiaohongshu.com/social/position"),
                 ("Origin", "https://job.xiaohongshu.com"), _JSON_CT, _ACCEPT_JSON),
        body={"positionName": "", "pageNum": 1, "pageSize": 100, "recruitType": "social"},
        crawler="xiaohongshu", items_path=("data", "list"),
        note="recruitType=social 社招；campus 走同一接口的另一个取值",
    ),
    ProbeSpec(
        source="xiaomi", method="GET",
        url="https://hr.xiaomi.com/website/api/agent/searchJobPage"
            "?keyword=AI&cityZhNames=&pageSize=20&pageNum=1",
        headers=(_UA_CHROME, ("Referer", "https://hr.xiaomi.com/website/opportunities.html")),
        crawler="xiaomi", items_path=("data", "list"),
        note="公开 GET 接口，站点无业务码闸门（直接读 data.list）",
    ),
    ProbeSpec(
        source="xiaomi_campus", method="GET",
        url="https://xiaomi.jobs.f.mioffice.cn/campus/",
        headers=(_UA_CHROME,), crawler="xiaomi_campus", kind="html",
        note="校招站是搜索框交互 + 拦截 search/job/posts，探针只验校招页 200",
    ),
)

REGISTRY: dict[str, ProbeSpec] = {spec.source: spec for spec in _SPECS}


def probe_table() -> dict[str, tuple]:
    """`source -> (method, url, headers, body)` 的裸视图（对照 crawler 常量用）。"""
    return {name: spec.probe_tuple() for name, spec in REGISTRY.items()}


# === 探测与判定 ===============================================================

_MIN_REDACT_LEN = 4      # 太短的 header 值（如 "2"）全局替换会误伤正文
_DETAIL_MAX = 100


def _utf8_stdout() -> None:
    """CI / PowerShell 下保证中文输出不乱码；pytest 捕获的 stdout 没有 reconfigure 时跳过。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _display_url(url) -> str:
    """报告里只留 `scheme://host/path`：去掉 query 与 fragment（appid / token 常藏在 query 里）。"""
    parts = urlsplit(str(url or ""))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def _redact(text, spec) -> str:
    """把出现在自由文本里的请求头真实值替换成 ***（报告只允许出现 header 名）。"""
    out = str(text or "")
    if spec is None:
        return out
    for _, value in spec.headers:
        if value and len(value) >= _MIN_REDACT_LEN:
            out = out.replace(value, "***")
    return out


def _one_line(text, limit) -> str:
    flat = " ".join(str(text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _snippet(text, spec=None) -> str:
    """响应正文片段：令牌类响应体直接不落盘；其余脱敏后最多 SNIPPET_MAX 字符。"""
    if spec is not None and spec.sensitive:
        return ""
    return _one_line(_redact(text, spec), SNIPPET_MAX)


def _err_text(exc, spec) -> str:
    return _one_line(_redact(f"{type(exc).__name__}: {exc}", spec), _DETAIL_MAX)


def _dig(payload, path: tuple[str, ...]):
    """按路径取子节点；路径断了返回哨兵 _MISSING（区别于「取到了空值」）。"""
    node = payload
    for key in path:
        if isinstance(node, dict) and key in node:
            node = node[key]
        else:
            return _MISSING
    return node


def _count(node) -> int:
    """条目计数：list/dict 取长度，字符串/数字/布尔按「有值即 1 条」。"""
    if node is _MISSING or node is None:
        return 0
    if isinstance(node, (list, tuple, dict, set)):
        return len(node)
    if isinstance(node, bool):
        return 1 if node else 0
    if isinstance(node, (int, float)):
        return 1 if node else 0
    if isinstance(node, str):
        return 1 if node.strip() else 0
    return 1


def _ms_since(started: float) -> int:
    return int(round((time.perf_counter() - started) * 1000))


def _base_row(source: str, spec: ProbeSpec | None) -> dict:
    """报告里一行的骨架（不含任何 header 真实值）。"""
    return {
        "source": source,
        "crawler": spec.crawler if spec else "",
        "status": "",
        "reason": "",
        "detail": "",
        "method": (spec.method or "") if spec else "",
        "url": _display_url(spec.url) if spec else "",
        "header_names": list(spec.header_names) if spec else [],
        "body": spec.body if spec else None,
        "http_status": None,
        "items": None,
        "elapsed_ms": None,
        "snippet": "",
        "note": spec.note if spec else "",
    }


def http_probe(spec: ProbeSpec, *, timeout: float = PROBE_TIMEOUT):
    """发一次只读请求（唯一联网入口；测试里 monkeypatch `requests.request` 即可断网）。"""
    kwargs: dict = {"headers": dict(spec.headers), "timeout": timeout}
    if spec.body is not None:
        kwargs["json"] = spec.body
    return requests.request(spec.method or "GET", spec.url, **kwargs)


def probe(source: str, *, timeout: float = PROBE_TIMEOUT) -> dict:
    """探测单个来源，返回报告行（状态见 STATUSES，成因见 REASON_*）。"""
    spec = REGISTRY.get(source)
    row = _base_row(source, spec)
    if spec is None:
        row.update(status=STATUS_SKIPPED, reason=REASON_UNKNOWN,
                   detail=f"静态注册表里没有 {source}")
        return row
    if not spec.method:
        row.update(status=STATUS_SKIPPED, reason=spec.skip_reason or REASON_SKIP,
                   detail="静态探针不复现这个接口（见备注）")
        return row

    started = time.perf_counter()
    try:
        resp = http_probe(spec, timeout=timeout)
    except requests.exceptions.RequestException as exc:   # 超时 / 连接 / 其它
        row["elapsed_ms"] = _ms_since(started)
        if isinstance(exc, requests.exceptions.Timeout):
            row.update(status=STATUS_TIMEOUT, reason=REASON_TIMEOUT, detail=_err_text(exc, spec))
        elif isinstance(exc, requests.exceptions.ConnectionError):
            row.update(status=STATUS_HTTP_ERROR, reason=REASON_CONNECTION,
                       detail=_err_text(exc, spec))
        else:
            row.update(status=STATUS_HTTP_ERROR, reason=REASON_REQUEST,
                       detail=_err_text(exc, spec))
        return row
    row["elapsed_ms"] = _ms_since(started)

    code = int(getattr(resp, "status_code", 0) or 0)
    text = getattr(resp, "text", "") or ""
    row["http_status"] = code
    row["snippet"] = _snippet(text, spec)
    if code != 200:
        row.update(status=STATUS_HTTP_ERROR, reason=REASON_HTTP_STATUS, detail=f"HTTP {code}")
        return row

    if spec.kind == "html":
        if len(text) >= MIN_HTML_CHARS:
            row.update(status=STATUS_OK, detail=f"页面 {len(text)} 字符（≥{MIN_HTML_CHARS}）")
        else:
            row.update(status=STATUS_EMPTY, reason=REASON_EMPTY,
                       detail=f"页面仅 {len(text)} 字符（<{MIN_HTML_CHARS}），多半被拦或改版")
        return row

    try:
        payload = resp.json()
    except ValueError as exc:   # requests.exceptions.JSONDecodeError 继承自 ValueError
        row.update(status=STATUS_PARSE_ERROR, reason=REASON_JSON, detail=_err_text(exc, spec))
        return row

    if spec.gate:
        path, expected = spec.gate
        got = _dig(payload, path)
        if got is not _MISSING and got != expected:
            row.update(status=STATUS_HTTP_ERROR, reason=REASON_API_GATE,
                       detail=_one_line(f"业务码 {'.'.join(path)}={got!r}，期望 {expected!r}",
                                        _DETAIL_MAX))
            return row

    if spec.items_path:
        node = _dig(payload, spec.items_path)
        if node is _MISSING:
            row.update(status=STATUS_EMPTY, reason=REASON_NO_PATH,
                       detail=f"响应里找不到 {'.'.join(spec.items_path)}")
            return row
        count = _count(node)
    else:
        count = _count(payload)
    row["items"] = count
    if count > 0:
        row.update(status=STATUS_OK, detail=f"取到 {count} 条")
    else:
        row.update(status=STATUS_EMPTY, reason=REASON_EMPTY, detail="解析成功但 0 条")
    return row


def run(sources=None, *, timeout: float = PROBE_TIMEOUT, only=None, skip=None) -> dict:
    """探测一批来源，返回可直接 json.dumps 的报告。"""
    names = list(sources or REGISTRY)
    unknown = sorted(set(only or ()) - set(REGISTRY))
    if unknown:
        raise ValueError(f"未知来源：{'、'.join(unknown)}；可选：{'、'.join(REGISTRY)}")
    skip_set = set(skip or ())
    selected = [n for n in names if (not only or n in set(only)) and n not in skip_set]
    rows = [probe(name, timeout=timeout) for name in selected]
    counts = Counter(r["status"] for r in rows)
    failing = [r["source"] for r in rows if r["status"] in HARD_FAILURES]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "params": {
            "timeout_seconds": float(timeout),
            "registry_size": len(REGISTRY),
            "snippet_max": SNIPPET_MAX,
            "min_html_chars": MIN_HTML_CHARS,
        },
        "total": len(rows),
        "counts": {status: counts.get(status, 0) for status in STATUSES},
        "failing": failing,
        "healthy": not failing,
        "sources": rows,
    }


def _cell(value) -> str:
    """Markdown 表格单元：转义竖线、压平换行。"""
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def render(report) -> str:
    """把报告渲染成 Markdown（终端与 `--write docs/crawler_health.md` 同一份）。"""
    p, c = report["params"], report["counts"]
    lines = [
        "# 爬虫存活探测（只读）",
        "",
        f"- 生成时间：{report['generated_at']}",
        f"- 探针：{report['total']} 个源（静态注册表 {p['registry_size']} 个）"
        f" · 单源超时 {p['timeout_seconds']:g}s",
        "- 汇总：" + " · ".join(f"{status} {c[status]}" for status in STATUSES),
        "- 结论：" + ("无硬失败（HTTP_ERROR / PARSE_ERROR / TIMEOUT 均为 0）"
                     if report["healthy"]
                     else f"硬失败 {len(report['failing'])} 个：{'、'.join(report['failing'])}"),
        "",
        f"> 只读探测：不写库、不改数据。请求头只记**名字**；响应正文最多 {p['snippet_max']} 字符，"
        "令牌类响应体不落盘；URL 去掉 query（appid / token 常在那里）。",
        "",
        "| 来源 | 状态 | HTTP | 条目 | 耗时(ms) | 说明 | 原因 |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in report["sources"]:
        lines.append("| " + " | ".join([
            row["source"],
            row["status"],
            "—" if row["http_status"] is None else str(row["http_status"]),
            "—" if row["items"] is None else str(row["items"]),
            "—" if row["elapsed_ms"] is None else str(row["elapsed_ms"]),
            _cell(row["detail"]) or "—",
            _cell(row["reason"]) or "—",
        ]) + " |")

    lines += ["", "## 逐源明细", ""]
    for row in report["sources"]:
        lines.append(f"### {row['source']} — {row['status']}")
        if row["method"]:
            lines.append(f"- 探针：`{row['method']} {row['url']}`")
            lines.append(f"- 请求头（仅名）：{'、'.join(row['header_names']) or '—'}")
        if row["detail"]:
            tail = f"（reason={row['reason']}）" if row["reason"] else ""
            lines.append(f"- 判定：{row['detail']}{tail}")
        if row["snippet"]:
            lines.append(f"- 响应片段：`{row['snippet'].replace('`', chr(39))}`")
        if row["note"]:
            lines.append(f"- 备注：{row['note']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def exit_code(report, *, strict: bool = False) -> int:
    """默认 0（健康快照不拦流水线）；`--strict` 时有硬失败返回 1。"""
    return 1 if strict and report.get("failing") else 0


# === 邮件（只有 SMTP_HOST + --send 才真发，否则 dry-run） ======================

def smtp_settings(env=None) -> dict:
    """从环境变量读 SMTP 配置。密码只在这里流转，绝不进报告 / 日志 / 打印。"""
    source = os.environ if env is None else env
    host = str(source.get("SMTP_HOST") or "").strip()
    user = str(source.get("SMTP_USER") or "").strip()
    raw_to = str(source.get("MAIL_TO") or source.get("SMTP_TO") or "")
    to = [addr.strip() for addr in raw_to.replace(";", ",").split(",") if addr.strip()]
    try:
        port = int(str(source.get("SMTP_PORT") or "587").strip() or "587")
    except ValueError:
        port = 587
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": str(source.get("SMTP_PASSWORD") or ""),
        "sender": str(source.get("SMTP_FROM") or user).strip(),
        "to": to,
        "starttls": str(source.get("SMTP_TLS") or "1").strip().lower() not in ("0", "false", "no"),
    }


def build_email(report) -> dict:
    """构造邮件文本（纯函数，不发信）：主题带计数，正文 = Markdown 报告。"""
    counts = report["counts"]
    day = str(report["generated_at"])[:10]
    verdict = "正常" if report["healthy"] else "异常"
    subject = (f"[crawler_health] {verdict} {day} · OK {counts[STATUS_OK]}/{report['total']}"
               f" · 失败 {len(report['failing'])}")
    summary = " · ".join(f"{status} {counts[status]}" for status in STATUSES)
    body = render(report) + f"\n汇总：{summary}\n"
    return {"subject": subject, "body": body}


def email_text(message, settings) -> str:
    """dry-run 时打印的「将发送内容」（不含 SMTP_USER / 密码）。"""
    return "\n".join([
        f"Subject: {message['subject']}",
        f"To: {', '.join(settings.get('to') or []) or '(未设置 MAIL_TO)'}",
        f"From: {settings.get('sender') or '(未设置 SMTP_FROM / SMTP_USER)'}",
        f"SMTP: {settings.get('host') or '(未设置 SMTP_HOST)'}:{settings.get('port')}"
        f"（starttls={settings.get('starttls')}）",
        "",
        message["body"],
    ])


def _smtp_send(message, settings) -> None:
    """真正发信（唯一会连 SMTP 的地方；测试里 monkeypatch 掉它即可）。"""
    if not settings.get("to"):
        raise ValueError("未设置 MAIL_TO，无法发信")
    mail = EmailMessage()
    mail["Subject"] = message["subject"]
    mail["From"] = settings["sender"]
    mail["To"] = ", ".join(settings["to"])
    mail.set_content(message["body"])
    with smtplib.SMTP(settings["host"], settings["port"], timeout=PROBE_TIMEOUT) as smtp:
        if settings.get("starttls"):
            smtp.starttls()
        if settings.get("user"):
            smtp.login(settings["user"], settings["password"])
        smtp.sendmail(settings["sender"], settings["to"], mail.as_string())


def deliver(message, settings, *, send: bool = False) -> str:
    """未显式 send 或没配 SMTP_HOST → 返回 "DRY-RUN"（不联网）；否则 "SENT" / "FAILED: ..."。"""
    if not (send and settings.get("host")):
        return "DRY-RUN"
    try:
        _smtp_send(message, settings)
    except Exception as exc:   # noqa: BLE001 - 发信失败不能带着堆栈把密码打出来
        return "FAILED: " + _one_line(f"{type(exc).__name__}: {exc}", _DETAIL_MAX)
    return "SENT"


def main(argv=None) -> int:
    _utf8_stdout()   # 放在 parse_args 之前：--help 的中文描述在 PowerShell / CI 下同样不乱码
    parser = argparse.ArgumentParser(description="16 个爬虫来源的只读存活探测")
    parser.add_argument("--timeout", type=float, default=PROBE_TIMEOUT,
                        help=f"单源超时秒数（默认 {PROBE_TIMEOUT:g}）")
    parser.add_argument("--only", action="append", default=None, metavar="SOURCE",
                        help="只探这些源，可重复（如 --only didi --only tencent）")
    parser.add_argument("--skip", action="append", default=None, metavar="SOURCE",
                        help="跳过这些源，可重复")
    parser.add_argument("--json", default=None, metavar="PATH",
                        help="结果另存为 JSON；用 - 打到标准输出")
    parser.add_argument("--write", nargs="?", const=str(DEFAULT_REPORT), default=None,
                        metavar="PATH",
                        help=f"同时写 Markdown 报告（默认 {DEFAULT_REPORT.relative_to(ROOT)}）")
    parser.add_argument("--email", action="store_true", help="构造邮件；默认 dry-run 只打印")
    parser.add_argument("--send", action="store_true",
                        help="配合 --email 真发（需 SMTP_HOST，且要设 MAIL_TO）")
    parser.add_argument("--strict", action="store_true",
                        help="有 TIMEOUT / HTTP_ERROR / PARSE_ERROR 时返回码 1")
    args = parser.parse_args(argv)

    try:
        report = run(timeout=args.timeout, only=args.only, skip=args.skip)
    except ValueError as exc:
        raise SystemExit(str(exc))
    text = render(report)
    print(text)

    if args.json:
        payload = json.dumps(report, ensure_ascii=False, indent=2)
        if args.json == "-":
            print(payload)
        else:
            Path(args.json).write_text(payload + "\n", encoding="utf-8")
            print(f"JSON：{args.json}")
    if args.write:
        out = Path(args.write)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Markdown 报告：{args.write}")
    if args.email or args.send:
        settings = smtp_settings()
        message = build_email(report)
        status = deliver(message, settings, send=args.send)
        if status == "DRY-RUN":
            print("DRY-RUN —— 未发送（需要 SMTP_HOST 且显式加 --send）")
            print(email_text(message, settings))
        else:
            print(f"邮件：{status}")
    return exit_code(report, strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
