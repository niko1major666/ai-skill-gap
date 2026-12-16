# 图像 JD 识别 POC（Sprint 1b）

> 脚本：`scripts/poc_image_jd.py` · 回归：`tests/test_poc_image_jd.py`
> 定位：**实验性 PoC**。把一张岗位截图 / 招聘海报扔给 OpenAI 兼容的视觉
> `chat/completions`，拿回 `{title, company, location, jd_text}` 四个字段。
> 它**不是**采集链路的一部分，也**不往语料库里写任何东西**（见文末「与语料入库的边界」）。

## 1. 怎么用

```powershell
# 1) 配置环境变量（只有 VISION_API_KEY 必填）
$env:VISION_API_KEY  = "sk-..."                       # PowerShell
set   VISION_API_KEY=sk-...                           # cmd
export VISION_API_KEY="sk-..."                        # bash / zsh
$env:VISION_BASE_URL = "https://api.openai.com/v1"    # 可选，默认即此
$env:VISION_MODEL    = "gpt-4o-mini"                  # 可选，默认即此

# 2) 跑一张图
python scripts/poc_image_jd.py path/to/job.png
python scripts/poc_image_jd.py job.jpg --out out/image_jd.json
python scripts/poc_image_jd.py job.webp --model qwen-vl-max --base-url https://dashscope.aliyuncs.com/compatible-mode/v1
```

| 环境变量 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `VISION_API_KEY` | 是 | — | 视觉模型 key。只进请求头 `Authorization: Bearer ...`，不进日志 / 输出 / 异常文本（报错回显里会被抹成 `***`） |
| `VISION_BASE_URL` | 否 | `https://api.openai.com/v1` | OpenAI 兼容网关地址；脚本自行拼 `/chat/completions`，末尾斜杠会被去掉 |
| `VISION_MODEL` | 否 | `gpt-4o-mini` | 必须是**支持图像输入**的模型名 |

命令行参数：`--model` / `--base-url` 覆盖同名环境变量，`--timeout` 单次请求超时（默认 60 秒），
`--out` 把结果另存 JSON（默认只打印到屏幕）。

**没有 `VISION_API_KEY` 时**：打印配置与用法说明，退出码 **2**，**不发起任何网络请求**，
也不会「退而求其次」去调文本模型或别的 key。

### 退出码

| 码 | 含义 |
|---|---|
| `0` | 成功：结果 JSON 打印到屏幕（`--out` 时同时落盘） |
| `2` | 缺 `VISION_API_KEY` 或没给图片路径（打印用法，不发请求） |
| `1` | 图片不可用 / 接口报错 / 模型输出无法解析成 JSON / 必填字段缺失（只打印一句可读原因，不甩栈） |

### 输出长什么样

```json
{
  "title": "大模型应用工程师",
  "company": "示例公司",
  "location": "北京",
  "jd_text": "岗位职责：\n1. 负责大模型应用的设计与落地；\n2. 熟悉 Python、RAG 与 Agent 开发。",
  "pii_counts": {}
}
```

- `title`、`jd_text` 是**必填**：缺任一项直接判失败（`ValueError: 缺少必填字段：...`）；
  `jd_text` 少于 **20 字**也算失败 —— 通常意味着只截到了标题或图太糊。
- `company`、`location` 允许为空字符串（图里没有就是没有，不让模型编）。
- `pii_counts` 记录本次打码命中的类别与处数；非空时命令行会多打印一行隐私提示。

## 2. 请求与解析口径

- 请求体是标准 `messages` + `image_url`：`system` 给字段约定，
  `user` 里是一条 `text` 指令 + 一条 `{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}`；
  `temperature=0`、`stream=false`，同一张图结果可回归。
- 响应**只取** `choices[0].message.content`（其它选择、其它字段一律不看）。
- 解析顺序：先从 content 里抓 ```` ```json ```` 代码块 → 再退回直接 `json.loads`；
  两步都不成，抛一句可读错误（回显模型原文前 120 字），**不把 `JSONDecodeError` 的栈甩给用户**。
- 字段清洗：单行字段折叠空白；`jd_text` 保留换行、去掉行首尾空白与行内多余空格。
- 隐私：四个字段都会过 `src/data/privacy.py` 的 `mask_pii`（确定性正则，不联网），
  邮箱 / 手机号 / 证件号 / 银行卡号 / 社交账号 / 详细住址会被替换成 `[邮箱已隐藏]` 这类占位符。

## 3. 支持哪些图

| 类型 | mime | 说明 |
|---|---|---|
| JPG / JPEG | `image/jpeg` | 手机截屏、招聘海报最常见 |
| PNG | `image/png` | 电脑截屏、导出长图 |
| WEBP | `image/webp` | 网页另存 |
| GIF | `image/gif` | 只取首帧（模型侧行为，脚本不做拆帧） |
| BMP | `image/bmp` | 兼容旧图 |

- 类型按**文件头（magic bytes）**判定，不看扩展名：把 PNG 改名成 `.jpg` 也能正确以 `image/png` 提交。
- 单张上限 **8 MB**（base64 后约 11 MB）；空文件、找不到文件、认不出文件头都会在发请求前失败。
- 脚本**不缩放、不裁剪、不旋转**图片，也不做 OCR 兜底；长图 / 超小图直接交给模型，识别质量由模型决定。

## 4. 已知限制（务必先看）

- **没有经过验证的真实样本**：本次交付只有单测（HTTP 全部 mock、图片是内存里造的假字节），
  **没有**在真实截图 / 海报上跑过准确率评测，也没有金标集。字段抽取质量、中英混排、表格与
  多列海报版式、手写体、水印遮挡都属于**未知**，不要据此对外宣称能力。
- **POC 不重试、不降级**：一次请求失败就报错退出；网关限流 / 超时 / 模型不支持图像输入由用户自行判断。
- **不做版面理解**：`jd_text` 是模型「照抄」的结果，可能带噪声（页眉页脚、二维码旁的小字、无关的公司介绍），
  也可能漏行；需要人工过目。
- **打码是正则的**：只覆盖 `mask_pii` 的几类直接联系方式；姓名、公司名、岗位名等正文仍可能间接识别个人，
  **不等于匿名化**。图片本身会发给第三方模型，敏感截图请自行评估。
- **价格与配额**：每次调用都要花钱；脚本没有做会话级配额（简历侧的配额见 `docs/privacy.md`）。
- **不计入指标**：本 POC 不影响 `docs/metrics.md`、`docs/source_health.md`、`docs/weekly_pulse.md` 的任何数字。

## 5. 与语料入库的边界（POC 不入库）

POC 的产出**只落在屏幕上或 `--out` 指定的文件**，边界如下：

- **不写** `data/processed/jobs.jsonl`、`data/processed/job_freshness.json`，
  也不写 `data/raw/**` 下的任何 CSV —— 除了 `--out` 指定的 JSON 外不产生文件。
- **不生成**语料字段：`job_id` / `source` / `skills` / `text_hash` / `first_seen_at` / `last_seen_at`
  一概没有，也不会被 `scripts/build_dataset.py`、`scripts/merge_jobs.py` 读取。
- **不做**去重、新鲜度跟踪、来源健康统计；同一张图跑两次不会留下任何痕迹。
- **不进 CI 的计数**：`tests/test_poc_image_jd.py` 用 mock 断言请求体与解析口径，
  测试**不含任何真实图片或真实 key**，也不会让语料快照 / 指标常量发生位移。
- 什么时候才谈「入库」：需要单独的接入设计 —— 图片来源授权、`job_id` 生成规则、
  正文与现有 16 个来源的去重口径、`source` 命名与新鲜度字段补齐、指标与快照的同步更新，
  这些都不在本 POC 范围内。在此之前，请把本脚本当作**一次性手验工具**。

## 6. 实测记录（2026-12-16）

- 端点/模型：DashScope 兼容模式 `https://dashscope.aliyuncs.com/compatible-mode/v1`，`qwen3-vl-plus`
- key 存放：仓库外 `%USERPROFILE%\.ai-skill-gap\vision-key.txt`（不提交、不入日志；`VISION_API_KEY` 环境变量注入）
- 样本 1（自造 900×620 PNG，含「AI 算法工程师（大模型方向）」+ 职责/要求 + 联系人电话邮箱）：
  输出 `title` 与 `jd_text` 与图上文字一致；模型主动省略了联系人行 → `pii_counts={}`
- 样本 2（自造 900×560 PNG，联系方式嵌在正文里）：同样抽对 `title`/`jd_text`，模型仍省略联系方式 → `pii_counts={}`
- 结论：当前模型倾向于**不输出招聘联系人信息**；`mask_pii` 仍保留作为纵深防御（单测已覆盖“含手机号/邮箱的模型输出”场景，`pii_counts={'邮箱':1,'手机号':1}`）。
- 未验证：真实截图（含水印/倾斜/复杂排版）、多图批处理、超长 JD 截断行为。
