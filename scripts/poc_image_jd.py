"""POC：把一张岗位截图 / 招聘海报转成结构化 JD JSON（实验性，结果不入语料库）。

流程：读本地图片 → base64 塞进标准 `messages` + `image_url`（data URL）→ 调 OpenAI 兼容的
`chat/completions`（`temperature=0`）→ 只取 `choices[0].message.content` → 先抓 ```json
代码块、再退回直接 `json.loads` → 校验必填字段 → 用 `src/data/privacy.py` 的 `mask_pii`
给手机号 / 邮箱打码 → 打印或存成 JSON。

用法：
    # 1) 配置环境变量（三选一；只有 VISION_API_KEY 必填）
    $env:VISION_API_KEY  = "sk-..."                    # PowerShell
    set   VISION_API_KEY=sk-...                        # cmd
    export VISION_API_KEY="sk-..."                     # bash / zsh
    $env:VISION_BASE_URL = "https://api.openai.com/v1"  # 可选，默认即此
    $env:VISION_MODEL    = "gpt-4o-mini"                # 可选，默认即此

    # 2) 跑一张图
    python scripts/poc_image_jd.py path/to/job.png
    python scripts/poc_image_jd.py job.jpg --out out/image_jd.json

退出码：
- `0` 成功（结果打印到屏幕，`--out` 时另存文件）；
- `2` 没有 `VISION_API_KEY`（**不调用任何模型**，打印配置与用法说明）；
- `1` 图片 / 接口 / 解析失败（只打印一句可读原因，不把栈甩给用户）。

边界（有意的取舍）：
- POC **不写** `data/processed/jobs.jsonl`，不碰 `job_id` / `source` / `skills` 等语料字段，
  也不做去重与新鲜度跟踪 —— 入库要走 `scripts/build_dataset.py` 的口径，另议；
- 只接受本地图片文件，不做截图抓取、不做 OCR 兜底、不重试；模型不可用时直接失败；
- 打码只覆盖 `mask_pii` 的正则类别（邮箱 / 手机号 / 证件号 / 银行卡 / 社交号 / 详细住址），
  公司名、岗位名等正文仍可能间接识别，**不是匿名化**；
- `VISION_API_KEY` 只出现在请求头里，不进日志、不进输出、不进异常文本。

详见 `docs/image-jd-poc.md`。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.privacy import mask_pii  # noqa: E402

ENV_API_KEY = "VISION_API_KEY"
ENV_BASE_URL = "VISION_BASE_URL"
ENV_MODEL = "VISION_MODEL"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

REQUEST_TIMEOUT = 60.0          # 单次视觉请求超时（秒）
MAX_IMAGE_BYTES = 8 * 1024 * 1024   # 单张图片上限 8 MB（base64 后约 11 MB）
MAX_TOKENS = 1500               # 模型输出上限：4 个字段的 JD 足够
MIN_JD_CHARS = 20               # jd_text 少于 20 字视为「只截到标题」，判失败
ERROR_BODY_MAX = 160            # 报错时响应正文最多展示多少字
SNIPPET_MAX = 120               # 解析失败时回显模型原文的上限

FIELDS = ("title", "company", "location", "jd_text")
REQUIRED_FIELDS = ("title", "jd_text")     # company / location 允许为空

SYSTEM_PROMPT = (
    "你是招聘信息抽取器。只输出一个 ```json 代码块，包含且仅包含四个字符串字段："
    "title（岗位名称，必填）、company（公司名，图里没有就填空字符串）、"
    "location（城市/工作地点，没有就填空字符串）、jd_text（岗位正文：职责与要求，"
    "照抄图中文字，按行换行，不要总结、不要补充图里没有的内容）。"
)
USER_PROMPT = "把这张招聘图片转成上述 JSON。"

# 按文件头判定类型，不信任扩展名（改名的 .jpg 也能挑对 mime）
_MAGIC = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
)
SUPPORTED_MIME = ("image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp")
_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*(.*?)```", re.DOTALL)


def _utf8_stdout() -> None:
    """CI / PowerShell 下保证中文输出不乱码；pytest 捕获的 stdout 没有 reconfigure 时跳过。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def _one_line(value, limit: int = SNIPPET_MAX) -> str:
    """压成一行并截断：错误文本 / 模型原文摘要都用它，避免把大段输出甩到屏幕。"""
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def vision_settings(env=None) -> dict:
    """从环境变量读视觉模型配置。`api_key` 只在这里流转，绝不进日志 / 输出 / 异常文本。"""
    source = os.environ if env is None else env
    base_url = str(source.get(ENV_BASE_URL) or "").strip().rstrip("/")
    return {
        "api_key": str(source.get(ENV_API_KEY) or "").strip(),
        "base_url": base_url or DEFAULT_BASE_URL,
        "model": str(source.get(ENV_MODEL) or "").strip() or DEFAULT_MODEL,
    }


def usage_hint() -> str:
    """没有 key（或没给图片）时打印的用法；纯文本，不含任何真实 key。"""
    return "\n".join([
        f"未配置 {ENV_API_KEY} —— 本 POC 不会调用任何模型，直接退出（退出码 2）。",
        "",
        "配置环境变量（三选一）：",
        f'  PowerShell:  $env:{ENV_API_KEY} = "sk-你的key"',
        f"  cmd:         set {ENV_API_KEY}=sk-你的key",
        f'  bash/zsh:    export {ENV_API_KEY}="sk-你的key"',
        f"  可选：{ENV_BASE_URL}（默认 {DEFAULT_BASE_URL}）、{ENV_MODEL}（默认 {DEFAULT_MODEL}）",
        "",
        "用法：",
        "  python scripts/poc_image_jd.py <岗位截图.jpg|png|webp|gif|bmp> [--out 结果.json] "
        "[--model 模型名] [--base-url 接口地址] [--timeout 秒]",
        "",
        "说明：docs/image-jd-poc.md（POC 结果不入语料库，不写 data/processed/）",
    ])



# === 图片 → data URL =========================================================

def sniff_mime(data: bytes) -> str:
    """按文件头判断图片 mime；认不出返回空串（调用方据此报「不支持的图片类型」）。"""
    for magic, mime in _MAGIC:
        if data.startswith(magic):
            return mime
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def load_image(path) -> tuple[bytes, str]:
    """读本地图片，返回 `(bytes, mime)`；任何不满足都抛带原因的 ValueError。"""
    file_path = Path(str(path))
    if not file_path.is_file():
        raise ValueError(f"找不到图片文件：{file_path}")
    size = file_path.stat().st_size
    if size == 0:
        raise ValueError(f"图片文件为空：{file_path.name}")
    limit_mb = MAX_IMAGE_BYTES / 1024 / 1024
    if size > MAX_IMAGE_BYTES:
        raise ValueError(f"图片过大：{size / 1024 / 1024:.1f} MB（上限 {limit_mb:g} MB）")
    data = file_path.read_bytes()
    mime = sniff_mime(data)
    if not mime:
        raise ValueError(
            "不支持的图片类型：需要 JPG / PNG / WEBP / GIF / BMP（按文件头判断，不看扩展名）"
        )
    return data, mime


def image_data_url(data: bytes, mime: str) -> str:
    """`data:image/jpeg;base64,...` —— OpenAI 兼容视觉接口的通用写法。"""
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def build_messages(data_url: str) -> list[dict]:
    """标准 messages：system 给字段约定，user 里同时给文字指令与 image_url。"""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": USER_PROMPT},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        },
    ]


def build_payload(data_url: str, model: str = DEFAULT_MODEL) -> dict:
    """chat/completions 请求体：`temperature=0` 保证同一张图结果稳定、可回归。"""
    return {
        "model": model or DEFAULT_MODEL,
        "messages": build_messages(data_url),
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "stream": False,
    }


# === 响应 → 结构化 JD ========================================================

def extract_content(response_json) -> str:
    """只取 `choices[0].message.content`；缺字段 / 为空都抛可读 ValueError。"""
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (TypeError, KeyError, IndexError):
        raise ValueError("模型响应里缺少 choices[0].message.content，无法解析") from None
    if isinstance(content, list):     # 少数兼容实现把 content 拆成 [{type:text,text:...}]
        content = "".join(
            str(part.get("text") or "") if isinstance(part, dict) else str(part)
            for part in content
        )
    text = str(content or "").strip()
    if not text:
        raise ValueError("模型返回的 content 为空（可能被安全策略拦截或超出 max_tokens）")
    return text


def parse_json_content(content: str) -> dict:
    """先抓 ```json 代码块，再退回直接 `json.loads`；失败给可读错误，不甩 json 的栈。"""
    text = str(content or "").strip()
    if not text:
        raise ValueError("模型返回为空，没有可解析的 JSON")
    candidates = [match.group(1).strip() for match in _FENCE_RE.finditer(text)]
    candidates.append(text)
    for candidate in candidates:
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(
        "模型输出里找不到可解析的 JSON 对象"
        f"（原文前 {SNIPPET_MAX} 字：{_one_line(text)}）"
    )


def _clean_single(value) -> str:
    """单行字段（title / company / location）：折叠所有空白。"""
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def _clean_text(value) -> str:
    """多行正文（jd_text）：保留换行，去掉行首尾空白与行内多余空格。"""
    text = str(value if value is not None else "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t\u3000]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip()


def validate_fields(raw) -> dict:
    """校验必填字段并打码。缺什么就说什么；`company` / `location` 允许为空字符串。

    打码走 `src/data/privacy.py` 的 `mask_pii`（确定性正则），命中的类别与处数放在
    `pii_counts` 里，便于调用方在界面上告诉用户「隐藏了几处联系方式」。
    """
    if not isinstance(raw, dict):
        raise ValueError("模型输出的 JSON 不是对象（需要 {title, company, location, jd_text}）")
    values = {
        "title": _clean_single(raw.get("title")),
        "company": _clean_single(raw.get("company")),
        "location": _clean_single(raw.get("location")),
        "jd_text": _clean_text(raw.get("jd_text")),
    }
    missing = [name for name in REQUIRED_FIELDS if not values[name]]
    if missing:
        raise ValueError(
            "缺少必填字段：" + "、".join(missing) + "（模型没在图上找到对应文字）"
        )
    if len(values["jd_text"]) < MIN_JD_CHARS:
        raise ValueError(
            f"jd_text 太短：{len(values['jd_text'])} 字（至少 {MIN_JD_CHARS} 字），"
            "图片可能只截到了标题或分辨率太低"
        )

    counts: dict[str, int] = {}
    for name in FIELDS:
        masked = mask_pii(values[name])
        values[name] = masked.text
        for label, amount in masked.counts.items():
            counts[label] = counts.get(label, 0) + amount
    values["pii_counts"] = counts
    return values


# === HTTP（唯一会联网的地方） ================================================

def _redact(text, secret) -> str:
    """把可能在报错文本里回显的 key 抹掉（key 不进日志 / 输出 / 异常文本）。"""
    out = str(text or "")
    if secret and len(str(secret)) >= 6:
        out = out.replace(str(secret), "***")
    return out


def _safe_text(response) -> str:
    """取响应正文用于报错展示；取不到就退回空串（不因报错再抛错）。"""
    try:
        return str(getattr(response, "text", "") or "")
    except Exception:  # noqa: BLE001 - 报错路径上不允许再冒新异常
        return ""


def _post_chat(payload: dict, settings: dict, *, timeout: float = REQUEST_TIMEOUT, post=None):
    """调 `<base_url>/chat/completions`。测试里 monkeypatch `requests.post` 或直接传 `post=`。"""
    url = str(settings["base_url"]).rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings['api_key']}",
        "Content-Type": "application/json",
    }
    sender = post or requests.post
    try:
        response = sender(url, headers=headers, json=payload, timeout=timeout)
    except (requests.RequestException, OSError) as exc:
        detail = _one_line(_redact(f"{type(exc).__name__}: {exc}", settings["api_key"]),
                           ERROR_BODY_MAX)
        raise ValueError("调用视觉模型失败：" + detail) from None

    status = getattr(response, "status_code", None)
    if status != 200:
        body = _one_line(_redact(_safe_text(response), settings["api_key"]), ERROR_BODY_MAX)
        raise ValueError(f"视觉模型接口返回 HTTP {status}：{body or '（无正文）'}")
    try:
        data = response.json()
    except Exception:  # noqa: BLE001 - 非 JSON 响应只回显截断文本，不甩栈
        body = _one_line(_redact(_safe_text(response), settings["api_key"]), ERROR_BODY_MAX)
        raise ValueError(f"视觉模型响应不是 JSON：{body}") from None
    return data


def run(image_path, *, settings=None, timeout: float = REQUEST_TIMEOUT, post=None) -> dict:
    """图 → 结构化 JD。失败统一抛可读 `ValueError`；没有 key 就失败，绝不悄悄换模型。"""
    config = dict(vision_settings() if settings is None else settings)
    if not config.get("api_key"):
        raise ValueError(f"未配置 {ENV_API_KEY}：不调用任何视觉模型")
    data, mime = load_image(image_path)
    payload = build_payload(image_data_url(data, mime), config.get("model") or DEFAULT_MODEL)
    response = _post_chat(payload, config, timeout=timeout, post=post)
    return validate_fields(parse_json_content(extract_content(response)))


def main(argv=None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(
        prog="poc_image_jd.py",
        description="POC：把一张岗位截图 / 招聘海报转成结构化 JD JSON（结果不入语料库）",
    )
    parser.add_argument("image", nargs="?", default=None,
                        help="岗位截图路径（JPG / PNG / WEBP / GIF / BMP）")
    parser.add_argument("--out", default=None, metavar="PATH",
                        help="把结果另存为 JSON（默认只打印到屏幕）")
    parser.add_argument("--model", default=None, help=f"覆盖 {ENV_MODEL}")
    parser.add_argument("--base-url", default=None, help=f"覆盖 {ENV_BASE_URL}")
    parser.add_argument("--timeout", type=float, default=REQUEST_TIMEOUT,
                        help=f"单次请求超时秒数（默认 {REQUEST_TIMEOUT:g}）")
    args = parser.parse_args(argv)

    settings = vision_settings()
    if args.base_url:
        settings["base_url"] = args.base_url.strip().rstrip("/")
    if args.model:
        settings["model"] = args.model.strip()
    if not settings["api_key"] or not args.image:
        print(usage_hint())
        return 2

    try:
        result = run(args.image, settings=settings, timeout=args.timeout)
    except ValueError as exc:
        print("失败：" + str(exc))
        return 1

    print(f"模型：{settings['model']} @ {settings['base_url']}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        print(f"JSON：{args.out}")
    if result.get("pii_counts"):
        summary = "、".join(f"{label} {amount} 处" for label, amount in result["pii_counts"].items())
        print(f"隐私：已用 src/data/privacy.py 的 mask_pii 打码（{summary}）")
    print("提示：POC 结果不入语料库（不写 data/processed/jobs.jsonl）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
