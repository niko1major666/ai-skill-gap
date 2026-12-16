"""图像 JD POC（`scripts/poc_image_jd.py`）的回归：请求体口径、解析容错、字段校验、打码、退出码。

三条硬约束：
1. **不联网** —— autouse 闸门把 `requests.post` 换成 AssertionError，用例里再按需换假实现；
2. **不提交图片 / 真实 key** —— 图片字节在内存里现造（只造文件头，POC 不解码像素），
   key 一律用 `sk-test-not-a-real-key` 这种明显假值；
3. **不碰语料** —— 断言只落在返回值与 stdout，POC 不写 `data/processed/`。
"""
import base64
import json
import pathlib
import struct

import pytest
import requests

from scripts import poc_image_jd as poc

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
DOC = REPO_ROOT / "docs" / "image-jd-poc.md"

# 假图：只要文件头能被 sniff_mime 认出来即可（POC 不解析像素）
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 60 + b"\xff\xd9"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 60
WEBP_BYTES = b"RIFF" + struct.pack("<I", 40) + b"WEBP" + b"\x00" * 40
NOT_IMAGE = "这不是图片".encode("utf-8")

FAKE_KEY = "sk-test-not-a-real-key"
TITLE = "大模型应用工程师"
JD_OK = "岗位职责：\n1. 负责大模型应用的设计与落地；\n2. 熟悉 Python、RAG 与 Agent 开发。"
JD_WITH_PII = ("简历请发 hr@example.com 或联系 13800138000。\n"
               "岗位职责：负责大模型应用的设计与落地，熟悉 Python 与 RAG。")


class FakeResponse:
    """最小响应对象：只实现 POC 真正用到的 `status_code` / `text` / `json()`。"""

    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {}, ensure_ascii=False)

    def json(self):
        if self._payload is None:
            return json.loads(self.text)      # 非 JSON 文本 → 抛 ValueError
        return self._payload


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """硬闸门：任何真实 HTTP 都算测试失败（用例里按需覆盖成假实现）。"""
    def _boom(*args, **kwargs):
        raise AssertionError("测试禁止联网：视觉接口必须由 mock 提供")
    monkeypatch.setattr(poc.requests, "post", _boom)


def _install_post(monkeypatch, response=None, exc=None):
    """装一个可控的假 `requests.post`，返回调用记录。"""
    calls = []

    def _post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        if exc is not None:
            raise exc
        return response

    monkeypatch.setattr(poc.requests, "post", _post)
    return calls


def _chat(content):
    """200 + `choices[0].message.content = content` 的假响应。"""
    return FakeResponse(200, {"choices": [{"message": {"role": "assistant", "content": content}}]})


def _jd(**over):
    data = {"title": TITLE, "company": "示例公司", "location": "北京", "jd_text": JD_OK}
    data.update(over)
    return data


def _settings(**over):
    base = {"api_key": FAKE_KEY, "base_url": "https://vision.example.com/v1",
            "model": "vision-test"}
    base.update(over)
    return base


def _image(tmp_path, name="job.png", data=PNG_BYTES):
    path = tmp_path / name
    path.write_bytes(data)
    return path


# === 1. 没有 key：退出码 2 + 清晰用法，且不发请求 ==============================

def test_no_key_exits_2_with_usage_and_no_request(monkeypatch, capsys, tmp_path):
    for key in (poc.ENV_API_KEY, poc.ENV_BASE_URL, poc.ENV_MODEL):
        monkeypatch.delenv(key, raising=False)
    image = _image(tmp_path)

    rc = poc.main([str(image)])

    out = capsys.readouterr().out
    assert rc == 2, "无 key 必须退出码 2"
    assert poc.ENV_API_KEY in out and "PowerShell" in out and "docs/image-jd-poc.md" in out
    assert "chat/completions" not in out, "无 key 时不得出现任何接口调用痕迹"


def test_missing_image_argument_also_exits_2(monkeypatch, capsys):
    monkeypatch.setenv(poc.ENV_API_KEY, FAKE_KEY)

    rc = poc.main([])

    assert rc == 2
    assert "用法" in capsys.readouterr().out


# === 2. 配置读取 ==============================================================

def test_settings_defaults_and_env_overrides():
    bare = poc.vision_settings(env={poc.ENV_API_KEY: "sk-x"})
    assert bare["api_key"] == "sk-x"
    assert bare["base_url"] == poc.DEFAULT_BASE_URL and bare["model"] == poc.DEFAULT_MODEL

    full = poc.vision_settings(env={
        poc.ENV_API_KEY: "sk-x",
        poc.ENV_BASE_URL: "https://gateway.example.com/v1/",
        poc.ENV_MODEL: "qwen-vl-max",
    })
    assert full["base_url"] == "https://gateway.example.com/v1"   # 末尾斜杠被去掉
    assert full["model"] == "qwen-vl-max"
    assert "sk-x" not in poc.usage_hint(), "用法文本里不得回显 key"


def test_settings_reads_os_env_when_no_mapping(monkeypatch):
    monkeypatch.setenv(poc.ENV_API_KEY, FAKE_KEY)
    monkeypatch.setenv(poc.ENV_MODEL, "env-model")
    monkeypatch.delenv(poc.ENV_BASE_URL, raising=False)

    settings = poc.vision_settings()

    assert settings["api_key"] == FAKE_KEY and settings["model"] == "env-model"
    assert settings["base_url"] == poc.DEFAULT_BASE_URL


# === 3. 请求体：标准 messages + image_url + temperature=0 =====================

def test_payload_is_standard_vision_messages_with_temperature_zero(tmp_path):
    data, mime = poc.load_image(_image(tmp_path))

    payload = poc.build_payload(poc.image_data_url(data, mime), "vision-test")

    assert payload["model"] == "vision-test"
    assert payload["temperature"] == 0
    assert payload["stream"] is False
    system, user = payload["messages"]
    assert system["role"] == "system" and isinstance(system["content"], str)
    assert user["role"] == "user"
    text_part, image_part = user["content"]
    assert text_part["type"] == "text" and text_part["text"]
    assert image_part["type"] == "image_url"
    url = image_part["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")
    assert base64.b64decode(url.split(",", 1)[1]) == data, "data URL 必须还原出原始字节"


def test_jpeg_image_is_sent_as_jpeg_mime(tmp_path):
    data, mime = poc.load_image(_image(tmp_path, "poster.jpg", JPEG_BYTES))

    assert mime == "image/jpeg"
    assert poc.image_data_url(data, mime).startswith("data:image/jpeg;base64,")


# === 4. 图片读取 ==============================================================

def test_mime_is_sniffed_from_magic_bytes_not_extension(tmp_path):
    renamed = _image(tmp_path, "actually_png.jpg", PNG_BYTES)
    assert poc.load_image(renamed)[1] == "image/png"
    assert poc.load_image(_image(tmp_path, "shot.webp", WEBP_BYTES))[1] == "image/webp"


def test_load_image_rejects_missing_empty_and_unknown(tmp_path):
    with pytest.raises(ValueError, match="找不到图片文件"):
        poc.load_image(tmp_path / "nope.png")

    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="为空"):
        poc.load_image(empty)

    with pytest.raises(ValueError, match="不支持的图片类型"):
        poc.load_image(_image(tmp_path, "notes.txt", NOT_IMAGE))


def test_load_image_rejects_oversized_file(tmp_path):
    big = tmp_path / "huge.png"
    big.write_bytes(PNG_BYTES + b"\x00" * poc.MAX_IMAGE_BYTES)

    with pytest.raises(ValueError, match="图片过大"):
        poc.load_image(big)


# === 5. 响应解析 ==============================================================

def test_extract_content_uses_only_first_choice():
    payload = {"choices": [
        {"message": {"content": "  第一顺位  "}},
        {"message": {"content": "后面的不算"}},
    ]}
    assert poc.extract_content(payload) == "第一顺位"


@pytest.mark.parametrize("payload", [
    {}, {"choices": []}, {"choices": [{"message": {}}]}, None,
])
def test_extract_content_reports_missing_content(payload):
    with pytest.raises(ValueError, match=r"choices\[0\]\.message\.content"):
        poc.extract_content(payload)


def test_extract_content_rejects_empty_content():
    with pytest.raises(ValueError, match="content 为空"):
        poc.extract_content({"choices": [{"message": {"content": None}}]})


def test_parse_json_prefers_fenced_block():
    content = "好的，结果如下：\n```json\n" + json.dumps(_jd(), ensure_ascii=False) + "\n```\n希望有帮助"

    parsed = poc.parse_json_content(content)

    assert parsed["title"] == TITLE and parsed["jd_text"] == JD_OK


def test_parse_json_falls_back_to_bare_json():
    content = json.dumps(_jd(), ensure_ascii=False)

    assert poc.parse_json_content(content)["title"] == TITLE


def test_parse_json_errors_are_readable_not_tracebacks():
    with pytest.raises(ValueError) as excinfo:
        poc.parse_json_content("抱歉，我看不清这张图。")
    message = str(excinfo.value)
    assert "JSON" in message and "抱歉" in message and "Traceback" not in message

    with pytest.raises(ValueError, match="找不到可解析的 JSON"):
        poc.parse_json_content('```json\n{"title": "x",}\n```')     # 代码块里是坏 JSON

    with pytest.raises(ValueError, match="为空"):
        poc.parse_json_content("   ")

    with pytest.raises(ValueError, match="找不到可解析的 JSON"):
        poc.parse_json_content("[1, 2, 3]")                          # 顶层不是对象


# === 6. 字段校验与打码 ========================================================

def test_validate_fields_names_the_missing_required_field():
    with pytest.raises(ValueError, match="title"):
        poc.validate_fields(_jd(title="   "))
    with pytest.raises(ValueError, match="jd_text"):
        poc.validate_fields(_jd(jd_text=""))
    with pytest.raises(ValueError) as excinfo:
        poc.validate_fields({"company": "示例公司"})
    assert "title" in str(excinfo.value) and "jd_text" in str(excinfo.value)


def test_validate_fields_enforces_jd_text_min_length():
    with pytest.raises(ValueError, match="jd_text 太短"):
        poc.validate_fields(_jd(jd_text="招算法工程师"))                    # 7 字

    with pytest.raises(ValueError, match="jd_text 太短"):
        poc.validate_fields(_jd(jd_text="岗" * (poc.MIN_JD_CHARS - 1)))   # 差一个字也不行

    ok = poc.validate_fields(_jd(jd_text="岗" * poc.MIN_JD_CHARS))
    assert len(ok["jd_text"]) == poc.MIN_JD_CHARS


def test_validate_fields_allows_empty_company_and_location():
    result = poc.validate_fields({"title": TITLE, "jd_text": JD_OK})

    assert result["company"] == "" and result["location"] == ""
    assert set(poc.FIELDS) <= set(result) and result["pii_counts"] == {}


def test_validate_fields_cleans_whitespace_but_keeps_jd_line_breaks():
    result = poc.validate_fields(_jd(title="  大模型   应用工程师 ", jd_text=JD_OK))

    assert result["title"] == "大模型 应用工程师"
    assert result["jd_text"] == JD_OK


def test_validate_fields_masks_phone_and_email_before_output():
    result = poc.validate_fields(_jd(jd_text=JD_WITH_PII))

    assert "hr@example.com" not in result["jd_text"]
    assert "13800138000" not in result["jd_text"]
    assert "[邮箱已隐藏]" in result["jd_text"] and "[手机号已隐藏]" in result["jd_text"]
    assert result["pii_counts"] == {"邮箱": 1, "手机号": 1}
    assert poc.validate_fields(_jd())["pii_counts"] == {}, "干净文本不应凭空产生打码计数"


# === 7. run：mock HTTP 端到端 =================================================

def test_run_end_to_end_with_mocked_http(monkeypatch, tmp_path):
    content = "```json\n" + json.dumps(_jd(jd_text=JD_WITH_PII), ensure_ascii=False) + "\n```"
    calls = _install_post(monkeypatch, _chat(content))

    result = poc.run(_image(tmp_path), settings=_settings(), timeout=12.5)

    assert len(calls) == 1
    call = calls[0]
    assert call["url"] == "https://vision.example.com/v1/chat/completions"
    assert call["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["json"]["model"] == "vision-test" and call["json"]["temperature"] == 0
    assert call["timeout"] == 12.5
    assert result["title"] == TITLE and result["company"] == "示例公司"
    assert result["location"] == "北京"
    assert "13800138000" not in result["jd_text"]
    assert result["pii_counts"] == {"邮箱": 1, "手机号": 1}


def test_run_without_key_never_sends_request(monkeypatch, tmp_path):
    calls = _install_post(monkeypatch, _chat("{}"))

    with pytest.raises(ValueError, match=poc.ENV_API_KEY):
        poc.run(_image(tmp_path), settings=_settings(api_key=""))
    assert calls == [], "没有 key 时不得发起请求，也不得改用别的模型"


def test_run_http_error_is_readable_and_redacts_key(monkeypatch, tmp_path):
    body = json.dumps({"error": {"message": f"Incorrect API key provided: {FAKE_KEY}"}})
    _install_post(monkeypatch, FakeResponse(401, payload=None, text=body))

    with pytest.raises(ValueError) as excinfo:
        poc.run(_image(tmp_path), settings=_settings())

    message = str(excinfo.value)
    assert "HTTP 401" in message
    assert FAKE_KEY not in message and "***" in message
    assert "\n" not in message, "报错必须是单行可读文本"


def test_run_connection_error_is_readable(monkeypatch, tmp_path):
    _install_post(monkeypatch, exc=requests.ConnectionError("getaddrinfo failed"))

    with pytest.raises(ValueError, match="调用视觉模型失败"):
        poc.run(_image(tmp_path), settings=_settings())


def test_run_non_json_response_is_readable(monkeypatch, tmp_path):
    _install_post(monkeypatch, FakeResponse(200, payload=None, text="<html>502 Bad Gateway</html>"))

    with pytest.raises(ValueError, match="不是 JSON"):
        poc.run(_image(tmp_path), settings=_settings())


# === 8. CLI：--out / 失败退出码 / 不甩栈 =======================================

def test_main_success_writes_json_and_reports_masked_pii(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv(poc.ENV_API_KEY, FAKE_KEY)
    monkeypatch.setenv(poc.ENV_BASE_URL, "https://vision.example.com/v1")
    monkeypatch.setenv(poc.ENV_MODEL, "vision-test")
    _install_post(monkeypatch, _chat(json.dumps(_jd(jd_text=JD_WITH_PII), ensure_ascii=False)))
    out_file = tmp_path / "out" / "image_jd.json"

    rc = poc.main([str(_image(tmp_path)), "--out", str(out_file)])

    out = capsys.readouterr().out
    assert rc == 0
    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert saved["title"] == TITLE and saved["pii_counts"] == {"邮箱": 1, "手机号": 1}
    assert "13800138000" not in out_file.read_text(encoding="utf-8"), "落盘内容也必须已打码"
    assert "JSON：" in out and "mask_pii" in out and "不入语料库" in out
    assert FAKE_KEY not in out, "屏幕输出不得回显 key"


def test_main_reports_failures_without_traceback(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv(poc.ENV_API_KEY, FAKE_KEY)
    monkeypatch.delenv(poc.ENV_BASE_URL, raising=False)
    monkeypatch.delenv(poc.ENV_MODEL, raising=False)
    image = _image(tmp_path)

    _install_post(monkeypatch, _chat("抱歉，这张图太模糊了，看不出岗位信息"))
    rc = poc.main([str(image)])
    out = capsys.readouterr().out
    assert rc == 1
    assert out.startswith("失败：") and "Traceback" not in out and "JSON" in out

    rc = poc.main([str(tmp_path / "nope.png")])
    out = capsys.readouterr().out
    assert rc == 1 and "找不到图片文件" in out and "Traceback" not in out


def test_cli_flags_override_env_settings(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv(poc.ENV_API_KEY, FAKE_KEY)
    monkeypatch.setenv(poc.ENV_BASE_URL, "https://vision.example.com/v1")
    monkeypatch.setenv(poc.ENV_MODEL, "vision-test")
    calls = _install_post(monkeypatch, _chat(json.dumps(_jd(), ensure_ascii=False)))

    rc = poc.main([str(_image(tmp_path)), "--model", "qwen-vl-max",
                   "--base-url", "https://other.example.com/v1/", "--timeout", "30"])

    assert rc == 0
    assert calls[0]["url"] == "https://other.example.com/v1/chat/completions"
    assert calls[0]["json"]["model"] == "qwen-vl-max" and calls[0]["timeout"] == 30.0
    assert "qwen-vl-max" in capsys.readouterr().out


# === 9. 文档锚点 ==============================================================

def test_doc_covers_env_images_limits_and_corpus_boundary():
    text = DOC.read_text(encoding="utf-8")

    for token in (poc.ENV_API_KEY, poc.ENV_BASE_URL, poc.ENV_MODEL,
                  "image/jpeg", "image/png", "image/webp",
                  "已知限制", "不入库", "data/processed"):
        assert token in text, f"docs/image-jd-poc.md 缺少：{token}"
