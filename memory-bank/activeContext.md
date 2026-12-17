# 活跃上下文（Active Context）

## 当前工作焦点
- **v1.13.1 已发布（补抓 + must 自动化）**：`bytedance` 202→212、`minimax` 41→49 → 语料 **4614** 条 / 79 家 / 15 源；零技能 586（12.7%）／技术岗 274/3443（8.0%）／发布覆盖 3747（81.2%）／唯一公司+标题 4383；`eval_all` 新增 must 统计（72.0% / 2.40 项每岗；句内 7103 / 章节 1059 / 兜底 2934）并写入 `docs/metrics.md`，新增 `tests/test_eval_all_must.py` 5 例；快照常量与文档同步，历史行零改动；测试 479 快测。
- **v1.13.0 已发布（语料全量刷新）**：13/15 源重抓后 bytedance 212 / minimax 49 补抓 → 语料 4240→**4614** 条 / 79 家 / 15 源（meituan_campus 306 条全重复归零）；零技能 311→586（12.7%），技术岗 274/3443（8.0%），发布覆盖 3747（81.2%），唯一「公司+标题」4383，技能命中 167/168（DVC 未出现）；docs 三报告重生成、快照常量与文档当前态数字同步、历史周表零改动。must 口径已重算 72.0% / 2.40 项岗（句内 7103 / 章节 1059 / 兜底 2934）。
- **v1.12.0 已发布（首屏 + 沙盘 + 周报 + 数据工具）**：① 首页/技能图谱改版（Hero、三步上手、5 KPI、Top20 横条带百分比、新技能速览、技能查询）；② 沙盘 v1 `src/matcher/what_if.py`（输入技能/目标岗位/每周学时/周数 → Δ匹配度排序方案 + 可投岗位增量，入口在差距报告折叠区）；③ `scripts/weekly_pulse.py` → `docs/weekly_pulse.md`（近 7 天差分，`as_of=max(last_seen_at)`，确定性）；④ `scripts/crawler_health.py`（16 源探测，`--email` 默认 dry-run）；⑤ `scripts/poc_image_jd.py` POC（VISION_* 环境变量，无 key 退出码 2，mask_pii 打码）。测试 474 快测（+88），语料指标未变。下一步：真实重抓验证周报、视觉 key 到位后跑 T3 真样本、README 补新功能说明。
- **v1.11.0 已发布（补移动端技能族 7 项）**：把 v1.8.0 挂账的「小红书 `ios/android/swift/oc/sdk` 别名核对」查到底——**不是别名写错，是整族词条缺失**（161 条词表里没有任何移动端技能）。实测小红书 59 条零技能里 74.6% 属「疑似词表缺词」，top token：ios 17 / android 8 / swift 7 / objective-c 5。补 `PROG.SWIFT` / `PROG.KOTLIN` / `PROG.OBJC` / `ENGINEERING.IOS` / `ENGINEERING.ANDROID` / `ENGINEERING.FLUTTER` / `ENGINEERING.REACTNATIVE` 后：零技能 **339→311（8.0%→7.3%）**、技术岗零技能 **322→294（8.8%→8.0%）**、小红书 **59→41（8.8%→6.2%）**；金标抽取 F1 不变（0.9565 / 0.9123），skill_pair Recall@5 不变（MRR 0.9229→0.9208）。**踩坑**：初版名字写「iOS 开发 / Android 开发」，其中「开发」是通用词，把 gold 里 Java 的 top-5 位次挤掉（resume Recall@5 0.2200→0.2000）；改名 iOS / Android 后恢复 0.2200。学习资源 106→113 项（新增 7 条官方文档/课程），测试 383→386。
- **v1.10.2 已发布（千问精判 uncertain 岗位）**：`pipeline.mjs --classify` 只导出规则拿不准的 427 条，用 `qwen3.8-flash` 分 4 批判定 → **drop 260 / keep 136 / unsure 31**；`apply-relevance` 只采纳 drop 并累积到清单，语料 4496→**4240**，零技能 11.1%→**8.0%**，发布覆盖 78.4%，清单 1938 条。流水线新增 `--data` 强制重建，零技能区间收紧到 5%~13%。测试 383。
- **v1.10.0 已发布（语料审查：剔除 1607 条非 AI/技术研发岗）**：新增 `src/data/job_relevance.py`（中文走 `job_family`，英文走「强技术信号 → 角色词/非软件域 → 通用技术词」顺序判定），用千问抽样验证 **131/131 一致（100%）**；剔除清单落 `configs/exclude_job_ids.txt`（1607 条，可 review），`merge_jobs.load_exclusions()` 在合并时过滤。语料 6098→**4240**，公司 81→**79**，零技能 22.7%→**8.0%**（技术岗 8.8% 不变），发布覆盖 73.2%→**78.4%**，技能命中仍 161/161。测试 355→383。副作用：1609 条记为「已消失」（刻意剔除）。
- **v1.9.1 已发布（华为校招接入 +47 条）**：`src/crawler/huawei_campus.py` 复用同一网关，`jobType=CR` → 109 条 / 11 页；技术族 104 条，56 条因 JD 过短被丢弃，入库 **47 条**（技能仅 10 种）。**校招接口匿名可访问，无需账号 cookie**（带/不带 cookie 都返回 109）。语料 6054→**4240**，来源 15→**16**，唯一「公司+标题」5798→4018，零技能 22.3%→8.0%，技术岗零技能 8.8%。已知限制：校招 JD 偏薄（只写学历/专业），对指标贡献小，价值在覆盖渠道。
- **v1.9.0 已发布（华为数据源修复：2 条 → 219 条）**：查明华为已迁站，老门户 `portalpub/getJob/newHr` 仅剩 2 条；找到新站接口 `recruitmentPosition/pub/getJobPage`（`X-HW-ID` + `x-jalor-tenantalias: hcm` 等请求头，`{"curPage":N,"pageSize":10,"jobType":"SR"}`，全站 578 条 / 58 页），重写 `src/crawler/huawei.py`（纯 requests，无需登录）。技术族过滤后 288 条原始 / 219 条入库，发布覆盖 0%→100%。语料 5837→**4240**，技能覆盖 160/161→**161/161（100%）**，零技能 1254→339（8.0%），技术岗零技能 8.5%。已知限制：华为技术岗零技能 46.9%（研发族含硬件/结构岗，真实情况，不放宽判定）。
- **v1.8.0 已发布（技术岗/非技术岗分层）**：新增 `src/data/job_family.py`（`classify_title` → tech / non_tech / unknown，技术标记优先）；`source_health` 新增「技术岗零技能」列与总览行，**状态阈值未改**。实测：全站零技能 339/4240（8.0%），其中**技术岗仅 219/3446（6.4%）**；快手 32.5% → **4.6%**（30/652）、小红书 37.4% → **8.3%**（53/641）——之前标「关注」的异常几乎全部来自职能岗。测试 335→350。下一步：小红书 `ios/android/swift/oc/sdk` 别名核对；滴滴 Moka 2 小时可行性。
- **v1.7.2 已发布（美团校招/实习接入 + 5 条新增岗位 + 经验沉淀）**：新增 `src/crawler/meituan_campus.py`（PC 版 `jobType` 过滤，匿名可用，三处注册）；抓 311 条技术类，按 `text_hash` 与社招比对**重叠 301 条（98.4%）**，真正新增 5 条 → 语料 **5832→4240**、来源 14→15、公司仍 81、零技能 1252→339（8.0% 不变）、发布覆盖 4196→3323（73.0%）、唯一「公司+标题」5645→4018；快照常量与 README/PROJECT_REPORT/memory-bank 已按实测同步（73 处）。新增 [`memory-bank/lessons.md`](lessons.md) 沉淀 6 条判断陷阱。测试 328→335。
- **v1.7.1 已发布（快手发布时间修复 + 零技能归因）**：`kuaishou.py::to_rows()` 社招分支原先写死 `publish_time=""`，现按 `releaseTime → publishTime → createTime` 取值并统一走 `fmt_publish_time`，`tests/test_kuaishou.py` 5 条回归；新增 `scripts/triage_zero_skill.py`（复用 `zero_skill_job_ids` 口径）得出「零技能率高 79.5%/75.6% 来自非技术岗」，故**不调阈值、不扩词表**；小红书 `ios/android/swift/oc/sdk` 约 40+ 条待核别名。测试 323→328，docs 零 diff。v1.8.0 方向：岗位「技术/非技术」标签 + 技术岗零技能率。
- **v1.7.0 已发布（脚本可移植性 + 公司别名 + 来源 triage 基线，tag `v1.7.0`）**：`analyze_skills.py` / `verify_real.py` / `install_playwright.ps1` / `setup_env.ps1` 的根路径改为 `__file__` / `$PSScriptRoot` 推导、`uv` 改为从 `PATH` 解析（`UV_EXE` 可覆盖），`tests/test_no_hardcoded_paths.py` 静态拦截回退；`src/data/normalize.py` 新增 `_COMPANY_ALIASES`（精确整串，`字节`→`字节跳动`，metrics 零 diff），并纠正 `configs/dataset.yaml` 的 `company_aliases` 是候选列名而非别名表；`.gitignore` 补 `.streamlit/secrets.toml` / `.env*` / `*.pem` / `*.key`；新增 `docs/source-triage-v1.7.md`（14 源体检 + 5 关注源处置）。语料仍 4240 条 / 79 家 / 14 来源，10 项门禁全绿。下一批：快手发布字段、快手/小红书零技能归因、美团接入。
- **v1.6.0 已发布（数据新鲜度 + 来源健康 + 简历隐私边界，tag `v1.6.0` / commit `01aae4f`）**：迭代 8 的 `source` / `crawl_time` / `first_seen_at` / `last_seen_at` / `is_active`、跨构建 `job_freshness.json`、近 7/30 天筛选与 14 来源健康报告全部带上；新增 `src/data/privacy.py`（上传前隐私确认、AI 增强默认关闭、外发前 PII 脱敏与 6,000 字截断、5 MB/30 页/5 万字/每会话 10 次限制），简历解析缓存改为 session 级。测试 296→**310**（308 快测 + 2 slow），语料/指标保持 4240 条 / 79 家、161/161（`docs/metrics.md` 零 diff）。
- **迭代 3 已完成（功能扩展 C1–C7 + 评测/CI 加固 D1–D7）**：规则学习路径、报告导出（md/docx）、多岗对比、反向岗位推荐、技能画像、公司×技能矩阵、简历补强建议；抽取/匹配回归基线 + 语料快照 + 覆盖率门槛（55%）+ 3.10/3.12 矩阵 + nightly + `docs/metrics.md`；测试 131→201 全绿（v1.3.1 后 203，迭代 6 后 213；W13–W16 数据扩充后 267：265 快测 + 2 slow；迭代 7 后 284：282 快测 + 2 slow；v1.5.0 后 285：283 快测 + 2 slow）
- 迭代 2 已交付（commit `5777ff9`）：技能 147→161、学习资源 11→106、`Skill.skip_extract` 修正「量化」噪声
- 迭代 1 已交付（commit `427f271`）：must/nice 三级判定、零技能岗位代理兜底、岗位内 tf 加权、简历解析缓存
- 线上：Streamlit 云端部署 + 每 6 小时保活（`/~/+/_stcore/health` 返回 200 `ok` 为唯一就绪判据）

## 权威数字（以 `docs/metrics.md` / `docs/source_health.md` 为准；2026-12-17 语料刷新后重跑 `eval_all.py` + `source_health.py`）

- 语料 **4614 条 / 79 家公司 / 15 个来源 / 4383 个唯一「公司+标题」**（合并原始 5486 → 过短 81 + 非 AI 工程岗 8 + 重复 783）；`merge_jobs.FILES` 有 16 个源 CSV，其中 `meituan_campus`（美团校招）306 条全是美团社招正文重复、去重归零，故来源 16→**15**（爬虫与配置保留，不删）
- 零技能岗位 **586 条（12.7%）**；技术岗零技能 **274 条 / 技术岗 3443 条（8.0%，职能岗不计入分母）**；约 98% 可用同公司相似岗位代理（v1.4 口径 1228/1252，未重算；中位 3 项）
- 发布时间覆盖 **3747 条（81.2%）**；超 30 天未更新 **400 条（8.7%）**；往期出现过、本轮未在架 **3021 条**
- 词表 **168 技能**（命中 **167/168（99.4%）**，仅 `ENGINEERING.DVC` 语料未出现）；学习资源 **113/168（67.3%）**，129 条资源
- 硬性要求 **72.0% 岗位 / 平均 2.40 项**（句内触发词 7103 / 章节归属 1059 / 占比兜底 2934；4614 条语料实测，eval_all 自动写入 metrics）；最高技能需求占比 **43.5%**（大模型）
- 抽取 F1 test 0.9565 / 全量 0.9123；TF-IDF Recall@5 skill_pair 0.9750 / resume_sentence 0.2200
- 测试 **482**（479 快测 + 3 slow）；覆盖率 CI 门槛 55%（以 CI 3.12 结果为准）

## 下一步（按价值排序）
1. **滴滴 Moka 校招/实习**（响应 AES 密文）：2 小时 timebox 的可行性验证仍未做；失败就记录「不可行 + 证据」，不无限期逆向
2. **快手发布覆盖率 26.7%**：v1.7.1 已修社招分支写死 `publish_time` 的问题，但需**真实重抓一次**才能确认（当前 docs/source_health.md 仍是修复前的旧数据）
3. **华为校招 JD 偏薄**：v1.9.1 只入库 18 条（56 条因 JD 过短被丢弃），可探 `jobType=TR`/实习或补详情接口，价值在补齐渠道而非指标
4. 阿里/智谱渠道探查（公开接口未找到，需继续探；找不到就写清楚）
5. 岗位订阅（邮件/站内提醒，收藏夹已交付）、BGE 进 CI（模型缓存化）
6. 词表扩容的持续判断：移动端补齐后，零技能里剩下的以「纯中文短 JD + 硬件/结构岗」为主，优先按「样本量 / 字段缺失 / 抽取漏抽 / 阈值」四分类归因，再决定是否扩词

## 活跃决策与考量
- 简历解析：**LLM 优先、正则兜底**（LLM 更准确完整，无 key 时降级）；但 **AI 增强默认关闭**，必须用户主动 opt-in
- 简历隐私：外发前强制 `mask_pii` + 前 6,000 字；联系方式只认本地正则（LLM 返回值忽略）；解析缓存只放 `st.session_state`，不进入跨会话缓存；差距报告的 AI 解读在未开启简历 AI 增强时不发送专业名称
- API key 获取：**环境变量优先、Streamlit secrets 兜底**，并过滤占位符/非 ASCII 值（避免 `.streamlit/secrets.toml` 占位符覆盖真实 key）
- 行业重要度：**数据驱动**（JD 需求频率），而非人工标定
- 匹配：差距报告「简历自由文本→技能」场景**优先用 BGE**（有评测实证）

## 重要模式与偏好
- 双路抽取（规则基线 + BERT-NER）互补、双路匹配（TF-IDF + BGE）
- 所有实验**诚实标注**（含失败：SiameseUIE F1=0、弱标注未达预期）
- 数据/脚本/测试分离；改动后必跑 pytest + 语法检查
- **上下文/输出预算按 `memory-bank/workingAgreements.md` 执行**：单文件单次 ≤400 行（大文件分页）、命令输出先过滤、里程碑后固化记忆并优先新开会话；不为省 token 牺牲安全、测试口径与关键决策
- **Streamlit 缓存必须绑定文件指纹**：`@st.cache_data` 不感知数据文件变化，云端会「代码新版、语料旧版」；缓存键参数用 `mtime_ns`/`size`，且**不要以下划线开头**（Streamlit 跳过这类参数）
- **含 PII 的数据不能用跨会话 `st.cache_data`**：简历解析结果只放 `st.session_state`；对外部 LLM 的调用必须先脱敏并单独取得用户同意，页面要显示实际隐藏了哪些类别

## 学习与洞察
- st.secrets 会读取本地 `.streamlit/secrets.toml` 占位符，覆盖环境变量 key → HTTP header latin-1 编码崩溃；key 获取应环境变量优先 + 过滤占位符
- `st.cache_data` 是跨会话缓存：把完整简历文本作为键会让 PII 在服务端长期驻留，且可能在后续会话命中；含个人数据的派生结果应放 `st.session_state`（会话结束释放）
- CI 只装轻量依赖（requirements.txt），测试需避免触发重依赖路径（如 PDF 文字 <10 字符会回退 OCR，需要 pymupdf，CI 未装）
- 快手 JD 含 U+2028/2029（行/段分隔符）：json.dumps(ensure_ascii=False) 保留裸字符，splitlines() 读回误当换行符截断 JSON → build_dataset 写时显式转义 + load_jobs 改用 split("\n")
- 弱标注无法替代人工标注的边界精度（NER 细粒度任务）
- 词表同时用于「JD 抽取」和「用户输入解析」时，宽泛写法会放大噪声：「量化」命中 6.31% 里大量是「可量化 / 量化指标」→ 用 `Skill.skip_extract` 把两侧词表分开（解析保留、抽取剔除），比直接删别名安全（不影响 F1、不影响用户输入）
- 覆盖率不足要区分「词表缺失」与「语料未出现」：161 技能里唯一零命中的是「联邦学习」，属于后者，不应为了指标好看删掉真实技能
- Moka 平台详情接口 necromancer 加密 → 用 Playwright DOM 抓渲染后明文
- 飞书招聘统一接口 `search/job/posts` → 拦截复用
- 华为门户已枯竭、阿里招聘分散、智谱渠道未公开（数据源客观限制）
- 简历工作年限正则需加数字前缀负向断言，否则「2023 年毕业」会被误识别为「23 年经验」
- Streamlit Community Cloud 保活（实测）：`/~/+/_stcore/health` 就绪 = 200 纯文本 `ok`、**休眠 = 400 空 body**；主页在两种状态下都是同一份前端 HTML 壳，休眠文案由 JS 渲染 → 只能看渲染文本或 health；点唤醒按钮后冷启动 2~5 分钟且页面可能整页白屏，必须轮询 health 判定，不能等「页面文本长度」
- 小红书 SPA 加载 `as.xiaohongshu.com` 安全 SDK 会给业务请求注入 `x-s` 头，但其招聘 `pageQueryPosition` 接口未强制校验签到签名 → requests 直连即可；SPA 首页无岗位列表，须进 `/social/position`（导航「社会招聘」）才触发列表 XHR
- Streamlit `download_button` 点击会触发 rerun：如果把报告只在 `if st.button(...)` 块里渲染，rerun 后块消失、下载随之丢失。正确做法是把报告/导出元信息写入 `st.session_state`，在块外用 session 数据渲染下载按钮
- Streamlit 带 `key` 的 `multiselect` 在选项集合变化（如切公司）时会保留旧值并被判为无效 → 直接变成空选择；key 里带上上下文（`cmp_jobs_{company}`）可让切公司后自动回到默认选择
- 学习路径不能只按优先级分阶段：P0 技能的先修可能落在 P2 阶段（RAG ← Embedding），必须把先修整体前移，否则「照着计划学」在顺序上不成立
- 需求加权覆盖率要给零需求技能留一个极小权重（0.001）：否则「类别里只剩冷门技能」时覆盖率会被算成 100%，掩盖真实短板