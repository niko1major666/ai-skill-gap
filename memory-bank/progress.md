# 进度（Progress）

## 什么能用（已完成）
- ✅ 发行 v1.13.1（2026-12-16）：补抓 `bytedance`（202→212）/`minimax`（41→49）→ 语料 4614 条 / 79 家 / 15 源（零技能 586=12.7%，发布覆盖 3747=81.2%）；`scripts/eval_all.py` 新增 must 统计（72.0% / 2.40 项每岗；句内 7103/章节 1059/兜底 2934）写入 metrics.md，新增 `tests/test_eval_all_must.py`（5 例）；快照常量 4614/79/4383。
- ✅ 发行 v1.13.0（2026-12-16）：语料全量刷新（13/15 源重抓 + bytedance 212 / minimax 49 补抓），4240→**4614** 条 / 79 家 / 15 源；零技能 586（12.7%）、技术岗 274/3443（8.0%）、发布覆盖 3747（81.2%）、唯一「公司+标题」4383、技能命中 167/168；`meituan_campus` 306 条全重复去重归零（源数 16→15，爬虫/配置保留）；docs 三报告与快照常量、README/PROJECT_REPORT/memory-bank 同步；must 口径重算 72.0% / 2.40 项岗；测试 479 快测。
- ✅ 发行 v1.12.0（2026-11-13）：首屏 UI + 技能图谱（Hero/三步/5 KPI/Top20 横条/新技能速览/技能查询）、目标岗位沙盘 v1（`what_if.py`，Δ匹配度排序 + 可投岗位增量，差距报告页折叠区）、技能需求周报（`weekly_pulse.py` → `docs/weekly_pulse.md`）、爬虫健康探针（`crawler_health.py`，16 源只读探测 + 可选 dry-run 邮件）、图像 JD POC（`poc_image_jd.py`，无 key 优雅退出、mask_pii 打码）；测试 386→474 快测（+88），语料与指标口径未动。
- ✅ 发行 v1.11.0（2026-11-13）：**补移动端技能族 7 项**（iOS / Android / Swift / Kotlin / Objective-C / Flutter / React Native）——v1.8.0 起挂账的「小红书 ios/android/swift/oc/sdk 别名核对」结论是**整族词条缺失**（不是别名写错）：小红书 59 条零技能里 74.6% 属「疑似词表缺词」，top token 为 ios 17 / android 8 / swift 7 / objective-c 5。补词条后零技能 **339→311（8.0%→7.3%）**、技术岗零技能 **322→294（8.8%→8.0%）**、小红书 **59→41（8.8%→6.2%）**；金标抽取 F1 不变（test 0.9565 / 全量 0.9123），skill_pair Recall@5 不变（MRR 0.9229→0.9208）；学习资源 106→113 项；测试 383→386。踩坑见 [`memory-bank/lessons.md`](lessons.md) 第 8 条（技能名不要带「开发」这类通用词，会污染 TF-IDF 匹配）
- ✅ v1.7.0 工程加固：脚本根路径与 `uv` 不再写死本机路径（4 个脚本）、公司别名显式映射（`字节`→`字节跳动`，精确整串）、`.gitignore` 覆盖 secrets/.env/证书、`tests/test_no_hardcoded_paths.py` 防回退；新增 `docs/source-triage-v1.7.md`（14 源体检基线：4240 条 / 79 家 / 14 来源，发布覆盖 73.0%，零技能 8.0%，重复 id 0 条）
- ✅ 数据采集：4614 条真实 JD / 79 家公司 / 15 个来源（腾讯/字节/小米/DeepSeek/华为/Kimi/MiniMax/快手/小红书/美团/滴滴/哔哩哔哩 + 英文科技岗位），含部门/发布时间与 `source` / `crawl_time` / `first_seen_at` / `last_seen_at` / `is_active` 新鲜度字段
- ✅ 技能抽取：规则基线（F1 0.957）+ BERT-NER（exact 0.636 / overlap 0.909，已恢复旧模型），161 技能（难度+重要度）
- ✅ 语义匹配：TF-IDF + BGE；口语化句子评测 Recall@5：BGE 0.54 vs TF-IDF 0.24（147 技能词表时期；161 技能下 TF-IDF 当前基线 0.2200，见 `docs/metrics.md`）
- ✅ 差距诊断：匹配度 + 缺失技能全清单 + P0/P1/P2 优先级 + 重要度（数据驱动）+ 难度 + 学习资源；AI 解读按简历专业生成迁移建议（无专业不展示）
- ✅ 简历解析：正则 + DeepSeek LLM 增强（姓名/工作经历/完整专业名）+ ATS 改进建议；**AI 增强默认关闭**，上传前需确认隐私说明，外发前强制脱敏并限 6,000 字（`src/data/privacy.py` + `docs/privacy.md`）
- ✅ 前端：Streamlit 三页面（技能图谱/简历匹配/差距报告），卡片式 UI、星级展示
- ✅ 工程：310 测试全通过（308 快测 + 2 slow；含保活脚本纯函数测试 + 小红书/哔哩哔哩/美团/滴滴爬虫解析测试 + 岗位标题过滤 + 岗位收藏纯函数 + Streamlit 缓存失效回归 + 数据新鲜度/来源健康/合并元数据回归 + PII 脱敏/上传限制/未授权不读取回归）、Docker、报告导出 Word、README + 项目报告
- ✅ 云端部署：依赖分层（requirements.txt 轻量 / requirements-ml.txt 重模型）、清洗数据 jobs.jsonl 入库、Streamlit secrets 支持、sys.path 兼容（Streamlit Community Cloud）
- ✅ SSH 推送：生成 ed25519 key + `~/.ssh/config` + 公钥，main 分支已同步远程（`niko1major666/ai-skill-gap`）
- ✅ GitHub 发行：public 仓库 + Description/Topics + MIT License + Release v1.0.0 + GitHub Actions CI（66 测试绿）+ README 三页面截图/徽章/在线体验链接
- ✅ 发行 v1.4.0（2026-10-26）：数据源扩充三家（哔哩哔哩 194 + 滴滴 387 + 美团 669），语料 4582→4240 条 / 79 家、零技能 25.4%→8.0%、must 56.5%→60.0%、测试 203→267；`docs/release-notes/v1.4.0.md` + 附注 tag，`release.yml` 自动建 Release；README 目录结构两处过期数字（13 爬虫模块 / 14 数据源、267 用例）同时修
- ✅ 发行 v1.5.0（2026-10-29）：把 v1.4.0 之后的 W18/W19 一并发版——简历经历分类、岗位收藏夹、云端缓存指纹、收藏夹文案修复；`pyproject` 1.4.0→1.5.0、`docs/release-notes/v1.5.0.md` + 附注 tag；语料/指标保持 4240 条 / 79 家、161/161，测试 267→285
- ✅ 发行 v1.6.0（2026-10-30）：数据新鲜度 + 来源健康 + 简历隐私边界；`src/data/privacy.py`（上传确认、AI opt-in、PII 脱敏、5 MB/30 页/5 万字/每会话 10 次）、session 级简历缓存、`docs/privacy.md`；`docs/source_health.md` 14 来源、`job_freshness.json` 4240 条 active；测试 296→310（308 快测 + 2 slow），语料/指标零变化
- ✅ 数据新鲜度 + 来源健康（2026-10-30，随 v1.6.0 发版）：`merge_jobs` 写 14 个来源与源 CSV 抓取时间；`freshness.py` 跨构建维护 first/last seen 与 active；差距报告支持近 7/30 天筛选、显示“N 天前更新”、超 30 天提示可能下线；`docs/source_health.md` 按来源统计规模/发布覆盖/零技能/超期并由 CI 校验；测试 285→296（294 快测 + 2 slow），语料/指标零变化
- ✅ LLM 生成式报告解读 + 学习计划：report_interpreter（DeepSeek，LLM 优先/模板兜底），差距报告页新增「AI 解读 + 学习计划」区块
- ✅ 快手爬虫：社招（逆向 sign HMAC-SHA256）+ 校招（POST 无 sign），共 1396 条完整 JD
- ✅ DeepSeek 详情：33 条从列表升级为完整 JD（平均 1267 字）
- ✅ BERT-NER 旧模型恢复：restore_ner.py 从 bert-base-chinese 重训 30 条人工标注，exact 0.545→0.636
- ✅ 简历解析优化：工作经历细粒度（职责/量化成果/技术栈）、work_years 正则 bug 修复、LLM skills 补充技能抽取、ATS 建议增强（姓名/经历完整性/量化）
- ✅ 云端保活（已修复）：GitHub Actions 每 6 小时探测 `/~/+/_stcore/health`（200 `ok` = 就绪 / 400 = 休眠），Playwright 建真实会话、休眠时点按钮并轮询 health 至就绪（冷启动实测 262 s），本地 `scripts/keepalive_app.py`（`--no-browser` 快速自检），交互式 `scripts/keepalive.sh`
- ✅ 小红书爬虫：`pageQueryPosition` 直连（无需签名）社招 864 + 校招 508，清洗后 1284 条完整 JD（含 jobType / publishTime），数据 3302→4586 条 / 78 家
- ✅ 技能重要度重算（4586 条语料）：147 技能中 9 升 / 34 降 / 104 不变；新分布 1:73、2:22、3:29、4:12、5:11；Top 大模型 36.2%、Python 36.0%、智能体 8.0%；同步更新 `test_skillkb` / `test_gap_analyzer` 分档断言
- ✅ 岗位标题过滤器：`src/data/job_filter.py`（黑名单：土木/建筑/施工/结构工程师等 34 词 + 白名单：AI/算法/数据等 31 词保护），`configs/dataset.yaml` 可开关与覆盖词表；构建时剔除 4 条非 AI 工程岗（4586→4582），重要度分档未变；新增 `tests/test_job_filter.py`（7 用例，含管线接入与禁用场景）
- ✅ 发行流水线：`.github/workflows/release.yml`（push `v*` tag → `gh release create`，Release 已存在时改走 `gh release edit` 更新正文；标题取 `docs/release-notes/<tag>.md` 首行），已发布 v1.2.0 / v1.3.0；`scripts/capture_screenshots.py` 可一键重截 README 预览图
- ✅ 迭代 1（缺陷修复）：`is_must` 由「全语料需求占比 ≥ 40%（实测最高 36.2% → 恒 False）」改为 `src/matcher/jd_requirements.py` 三级判定（句内触发词 → 章节标题 → 占比兜底），57.0% 岗位可判出硬性要求（1.48 项/岗）；零技能岗位（1085 条）改用 `src/matcher/job_neighbors.py` 同公司相似岗位代理（覆盖 98.7%，中位 4 项）并标注来源，不再误显示「已覆盖全部技能」；匹配度加入岗位内强调度 `base × (1 + ln tf)`（45.2% 岗位有 tf≥2）；`rule_baseline.extract()` 单次扫描同时产出 span + 词频（避免冷启动 9s→18s）；简历解析按文本缓存 + LLM 超时 90s→25s 重试一次；测试 108 → 122
- ✅ 迭代 2（KB 内容补全）：技能 147 → 161 —— 新增 16 项 JD 高频缺失技能（视觉语言模型 5.87%、Function Calling 4.60%、MCP 2.75%、视频生成 2.58%、扩散模型 2.36%、偏好对齐 1.70%、昇腾 1.70%、长上下文 1.16%、DeepSeek 1.05%、Qwen / Llama / GLM / 世界模型 / 具身智能 / LangGraph / Dify），合并 2 个零命中冗余项（文本向量化→Embedding、华为云→云计算，别名保留）；学习资源 11 → 106 项（覆盖 Top 80 需求技能中的 77 项）；新增 `Skill.skip_extract` 机制修正「量化」误匹配（6.31% → 1.07%，importance 4→2，简历侧仍能解析「量化」）；技能命中 161/161（仅「联邦学习」语料未出现），抽取全语料 11.0s；新增 `tests/test_learning_resources.py`（6 用例）+ 词表/抽取回归用例，测试 122 → 131
- ✅ 迭代 3（功能扩展 C1–C7 + 评测/CI 加固 D1–D7）：
  - C1 规则版学习路径 `src/matcher/learning_path.py`（P0/P1/P2 三阶段 + 先修拓扑排序 + 难度→学时 + 周数，无 API key 也出计划，`prereq_note` 提示缺口外前置）
  - C2 报告导出 `src/app/report_export.py`（Markdown / docx，文件名清洗；报告存 session，`download_button` rerun 后仍可下载）
  - C3 多岗位对比 `src/matcher/job_compare.py`（匹配度、P0 数、共性缺口、各岗独有缺口、优先投递）
  - C4 公司 × Top 12 技能矩阵 `src/data/skill_stats.py`（技能图谱页 ProgressColumn 条形表，不引新依赖）
  - C5 简历补强建议 `src/data/resume_advice.py`（原文命中→改写要点，未命中→小项目建议，数字一律占位符不编造）
  - C6 反向岗位推荐 `src/matcher/job_recommender.py`（按「公司+标题」去重，must/nice 加权，Top 10 + 最该补 3 项，`st.cache_data` 缓存）
  - C7 技能画像 `src/matcher/strength_profile.py`（按类别的需求加权覆盖率 + 最大短板）
  - D1/D2 指标回归测试：抽取 F1（test 0.9565 / 全量 0.9123，容差 1pt）、TF-IDF Recall@5（skill_pair 0.9750 / resume_sentence 0.2200，容差 2pt）
  - D3 语料快照：4240 条 / 79 家 / 4018 唯一「公司+标题」/ 字段与 job_id 唯一（slow 用例校验全语料 161/161 覆盖、零技能占比 20~28%）
  - D4/D5 CI：覆盖率门槛 55%（实测 58%）+ Python 3.10/3.12 矩阵 + pip 缓存 + concurrency；`slow` 标记（全语料遍历）由 nightly 全量跑
  - D6 `scripts/eval_all.py` → `docs/metrics.md`（抽取/匹配/覆盖/阈值四节，无时间戳可 diff），CI main 分支校验报告未过期
  - D7 `scripts/validate_kb.py`（词表 id/别名冲突/类别/难度 + 资源 skill_id/重复 title/非法 url）+ `compileall`，CI 前置拦截
  - 测试 131 → 201（迭代 3）→ 203（v1.3.1）→ 207（迭代 5）→ 213（迭代 6：211 快测 + 2 slow）→ 222（数据扩充工具化：220 快测 + 2 slow）→ 236（哔哩哔哩：234 快测 + 2 slow）→ 250（滴滴：248 快测 + 2 slow）→ 267（美团：265 快测 + 2 slow）→ 284（迭代 7：282 快测 + 2 slow）→ 285（缓存指纹修复：283 快测 + 2 slow）→ 296（数据新鲜度 + 来源健康：294 快测 + 2 slow）→ 310（简历隐私/PII/上传限制：308 快测 + 2 slow）；快测约 60s
- ✅ README 界面预览补两张「区域截图」（`scripts/capture_screenshots.py --page company_matrix|gap_compare`）：**公司 × Top 12 技能**（技能图谱页 ProgressColumn 矩阵，行=公司按 JD 数降序、值=该公司 JD 命中比例；`demand_matrix` 由公司名字母序改为 JD 数降序，避免 1~2 条 JD 的小公司以 0%/100% 占满首屏，新增 `test_matrix_companies_sorted_by_job_count_desc`）与**多岗位对比初始界面**（差距报告页第二种模式：选公司 → 勾 2~4 岗 → 技能留空沿用简历匹配结果 → 开始对比）；脚本新增区域裁剪（`stMainBlockContainer` 定宽 + 内层 `stMain` 滚动，因为 Streamlit 不滚 window）、模式切换与公司下拉选择，`--page all` 一次出 3 整屏 + 2 区域共 5 张；两段介绍改用实测数字（Top 12 需求占比、跨公司对比、31/78 家 JD≤2 的读图提示）
- ✅ 迭代 6（抽取口径 + 学习路径联动）：`ENGINEERING.UNITTEST` 加 `skip_extract: [测试]`（JD 命中 339 条 / 11.37% → 13 条 / 0.28%，其中 508 条只靠裸「测试」；`recalc_importance` 后 importance 5→1；gold F1 三项零变化，新增 `test_skip_extract_ignores_generic_testing_words` / `test_unittest_alias_only_for_user_input`）；`build_learning_path(..., learned=...)` 支持「已学进度」——命中的技能移出路径并计入 `path.skipped`、视作已具备先修（不再提示前置缺口），页面差距报告改为 session 渲染（勾选即时重排、报告不再因 rerun 消失），AI 解读按「岗位 + 技能」缓存避免重复调用；新增 4 个 `test_learning_path` 用例 + AppTest 勾选回归，测试 207 → 213
- ✅ 数据扩充工具化（已随 v1.4.0 发布）：`scripts/preflight_new_source.py` 只读体检——把「加数据 → 常量/阈值/文档同时红」的判断前移：清洗结构、job_id 冲突（`merge_jobs` keep=first 静默丢行）、正文跨源重复（`build_dataset` text_hash keep=first，公司归属看 FILES 顺序）、公司写法分裂（无别名表）、新源零技能率、**合并后**零技能占比与技能覆盖、must 占比偏移（±3pt），并可选比对 CSV 自带 skills 列找词表缺口；退出码有 FAIL 即 1，可作为合并前的闸门。现有语料自检复现 4582/78/1162/160/56.5%/1.49 项每岗/句内 4830·章节 175·兜底 1804（与 `docs/metrics.md` 一致）。新增 `tests/test_preflight_new_source.py`（9 用例，含「把已在语料里的源当新数据 → 全量重复、规模不变」回归）；新增 `memory-bank/dataOnboarding.md` 作为加数据的唯一 SOP（摄入格式 / 双处注册 / 体检判定表 / 四处常量清单 / 五个静默坑 / 当前基线 / 单公司零技能率 / 成本 / PR 自检清单）
- ✅ 接入哔哩哔哩（已随 v1.4.0 发布）：`src/crawler/bilibili.py` 走匿名 CSRF（`X-AppKey` + `X-CSRF`，token 由 `api/auth/apply/csrf/token` 签发，`code=-3` 自动刷新重试一次），社招 87 + 校招 117 = 204 条（响应自带全文 JD）。全站 876 条里技术类 184（零技能 2.2%）+ AI类 20（0%），其余运营/内容/设计岗 42%~82% 零技能 → 默认只落技术/AI（`--all` 全量），体检预演全绿；合并构建后语料 4582→4776 条 / 79 家（零技能 25.4%→24.4%、must 56.5%→57.5% / 1.66 项每岗、tf≥2 45.3%、覆盖仍 161/161），`recalc_importance` 6 项微调；新增 `tests/test_bilibili.py`（14 用例），测试 222→236
- ✅ 接入滴滴（已随 v1.4.0 发布）：`src/crawler/didi.py` 用公开 GET（`recruit-portal-service/api/job/front/list`，无 token / 无签名）抓社招 1081 条，`items[]` 自带 `jobDuty` + `jobQualification` 全文。**坑：`size` 上限 100**——传 200 返回 `meta.code=10039`「拦截返回」+ `data=null`（HTTP 仍 200，只看状态码像「没岗位」），爬虫校验业务码并对「空页但只拿到 N/total」显式抛错；SPA 入口 bundle 无 `/api` 字符串，接口靠 Playwright 抓 XHR 定位（`scripts/probe_didi.py`）。技术类 423 条（零技能 11.8%、平均 5.3 项技能），运营 53.7% / 产品 65.6% / 安全 75.0% 零技能 → 默认只落技术（`--all` 全量），入语料 387 条（源内重复 35 条被去重）；校招在 Moka（列表接口返回 AES 密文）未接入。合并构建后语料 4776→5163 条 / 80 家（零技能 24.4%→23.5%、must 57.5%→57.7% / 1.69 项每岗、tf≥2 45.7%、覆盖仍 161/161），`recalc_importance` 6 项微调；新增 `tests/test_didi.py`（14 用例），测试 236→250
- ✅ 接入美团（已随 v1.4.0 发布）：`src/crawler/meituan.py` 走移动端公开 POST（`official/mobile/job/getJobList`，无 token / 签名 / cookie）抓社招 3231 条，`list[]` 自带 `jobDuty` + `jobRequirement` 全文。**三个坑**：① 分页参数必须嵌在 `page` 对象里（PC 版同名接口收顶层 `pageNo` 且把 `pageSize` 锁死 20；移动版 `pageSize` 实测上限 1000、固定用 200，17 页抓完）；② `u_query_id` / `r_query_id` 是「本次查询」token，**整轮翻页必须复用**——每页换新会被当成新搜索、永远返回第 1 页（17 页只有 200 条唯一岗位，`totalCount` 仍是 3231）→ 爬虫按 job_id 去重，并在「整页无新增」/「唯一条数 < total」时抛错；③ `jobShareType=2`（2326 条）免 token 但正文全空，固定用 `1`；接口靠 Playwright 抓 `/m/position` 的 XHR 定位（`scripts/probe_meituan.py`）。技术类 681 条（零技能 6.0%、平均 6.7 项技能），零售 90.6% / 销售客服 97.0% / 职能 71.1% / 运营 48.1% / 产品 37.0% 零技能 → 默认只落技术类（`--all` 全量 3231），入语料 669 条（源内重复 11 条被去重）；校招/实习走 PC 版 `jobType`（196 / 371 条）待接入。合并构建后语料 5163→4240 条 / 79 家（零技能 23.5%→8.0%、must 57.7%→60.0% / 1.80 项每岗、tf≥2 49.2%、覆盖仍 161/161），`recalc_importance` 16 项微调；新增 `tests/test_meituan.py`（17 用例），测试 250→267
- ✅ 协作约定：新增 `memory-bank/workingAgreements.md`（上下文/输出预算、命令输出过滤、里程碑记忆固化、新会话交接、不得牺牲的例外清单），供后续会话直接执行
- ✅ 迭代 7（求职闭环）：简历经历新增 `kind`（`work` / `internship` / `project` / `other`）——LLM 先判定，缺省时正则按章节标题 → 角色关键词 → 组织关键词推断，教育经历明确跳过；`ResumeProfile` 增加 `work_experiences` / `project_experiences` / `other_experiences`，简历页按类型分组展示并加类型标签，ATS 建议分别提示「缺工作/实习」与「缺项目」（全为 other 时不重复打扰）；新增 `src/matcher/job_favorites.py` 纯函数（公司+归一化标题去重、上限 20、`?fav=` 编解码、按 job_id 从语料还原），`JobSuggestion` 补 `job_id`；`app.py` 侧边栏跨页面收藏夹（查看/移除/导出 JSON），差距报告页与简历推荐 Top10 一键收藏，收藏写 `st.query_params` 刷新不丢；新增 `tests/test_job_favorites.py`（9 用例）+ 经历分类/ATS 用例 + recommender job_id 用例 + AppTest 收藏回归，测试 267→284；语料与指标不变
- ✅ 修复线上旧语料（2026-10-27）：线上截图 4582 条 / 78 家（旧版），但代码已有收藏夹 → `@st.cache_data` 不随 `jobs.jsonl` 更新失效。`app.py` 新增 `_file_fingerprint()`（路径 + mtime_ns + size），`load_core` / `load_engine` / `load_jobs` / `extract_corpus` / `_recommendations` 的缓存键都带指纹；踩坑：Streamlit 跳过下划线开头的参数，`_mtime_ns`/`_size` 实际不参与哈希，已改正常参数名并加回归用例，测试 284→285
- ✅ 文档数字统一（以 `docs/metrics.md` 为准，`eval_all.py` 重跑零 diff）：零技能 1085→1104（24.1%）、代理 98.7%→98.1%（中位 3 项）、must 57.0%→56.8%（1.50 项/岗）、最高需求占比 36.2%→36.1%；`PROJECT_REPORT.md` 1799 条/74 家/147 技能/56 用例 → 4582/78/161/207，数据源表改「去重后」口径并补快手/小红书/Kimi/MiniMax；`techContext` 66→207 测试、8→11 源

## 量化指标（当前）
| 项 | 值 |
|---|---|
| 数据规模 | 4614 条 / 79 家公司 / 15 个来源（合并原始 5486 → 过短 81 + 非 AI 工程岗 8 + 重复 783）；唯一「公司+标题」4383 个；`meituan_campus` 306 条与美团社招重复、去重归零故来源 16→15 |
| 技能抽取 F1 | 规则 0.957 / BERT-NER 0.636(exact) 0.909(overlap) |
| 匹配 Recall@5 | skill_pair 0.9750（MRR 0.9208）/ resume_sentence 0.2200；BGE 0.54 vs TF-IDF 0.24（口语化句子，147 技能词表时期） |
| 需求强度判定 | 72.0% 岗位识别出 ≥1 项硬性要求（平均 2.40 项/岗；句内 7103 / 章节 1059 / 兜底 2934；eval_all 自动写入 metrics.md） |
| 零技能兜底 | 586 条零技能岗位（12.7%）中约 98% 可代理，中位 3 项技能；技术岗零技能 274 条 / 技术岗 3443 条（8.0%，职能岗不计入分母） |
| KB 技能覆盖 | 167/168 技能可在 JD 中命中（99.4%，仅 `ENGINEERING.DVC` 语料未出现，保留词条）；168 = 161 + v1.11.0 移动端 7（原 161 = 147 + 新增 16 - 合并 2） |
| 学习资源覆盖 | 113/168 技能（67.3%），共 129 条资源 |
| 数据新鲜度 | 发布时间覆盖 3747 条（81.2%）；超 30 天未更新 400 条（8.7%）；往期出现本轮未在架 3021 条（`docs/source_health.md`） |
| 回归基线 | 抽取 F1 0.9565(test)/0.9123(全量)、TF-IDF Recall@5 0.9750/0.2200；`docs/metrics.md` 自动生成 |
| 测试 | 482 用例（479 快测 + 3 slow nightly）；覆盖率以 CI 3.12 结果为准，门槛 55% |

## 待构建（按价值）
1. 阿里/智谱数据补充（需探查招聘渠道）
2. 美团校招 / 实习（PC 版 `jobType`，校招 196 / 实习 371，JD 齐全）与滴滴校招（Moka AES 密文）补齐
3. `company_aliases` 别名表接进 `normalize_company()`；`merge_jobs` / `analyze_skills` / `verify_real` 的绝对路径改相对
4. 岗位订阅/提醒（收藏夹已交付）；BGE 进 CI（模型缓存化，可复现 0.54 vs 0.24 的对比）

## 当前状态
- Streamlit 运行中：http://localhost:8531
- 云端部署已就绪：Streamlit Community Cloud（secrets 填 `DEEPSEEK_API_KEY`，详见 README「云端部署」）；2026-10-27 验证首屏 **4240 条 / 79 家**（缓存指纹修复 commit `086602a`）
- DeepSeek API key 已配置到用户环境变量
- 首屏冷启动（v1.3.1）：全语料抽取 24.3s → 1.5s（`str.find` 替代逐 token `re.finditer`，输出逐条一致），默认首屏不再 import sklearn；本机 AppTest 首屏 32s → 3.9s
- 版本元数据（v1.3.1）：`pyproject.toml` 的 `version` 由 `0.1.0` 对齐为 `1.3.1`；README 加动态 Release 徽章 + 「版本与发布」章节 + 路线图 W10；新增 `docs/RELEASING.md`（含重打 tag 路径）与 `tests/test_release_metadata.py`（pyproject 版本必须等于最新 `docs/release-notes/vX.Y.Z.md`，漏改即红）
- v1.6.0 已发布：数据新鲜度 + 来源健康 + 简历隐私边界，tag `v1.6.0`（commit `01aae4f`），Release 由工作流创建；本地 308 快测 + 2 slow 全绿，main CI 的 3.10/3.12 + metrics 全绿；上一版本 `v1.5.0`（求职闭环：经历分类 + 岗位收藏夹 + 云端缓存修复）
- CI：v1.6.0 已全绿（`metrics` + `test (3.10)` + `test (3.12)`）；本地 **308 快测 + 2 slow = 310 用例**（3.10 不跑覆盖率；3.12 覆盖率门槛 55%）
- AppTest「3.10 超时」根因（已定位并修复）：不是 AppTest 挂起，而是 `pytest --cov` 在 3.10 上走 `sys.settrace` 逐行追踪，把首屏「全语料抽取」的约 160 万次 Python 层 `re.finditer` 放慢约 15 倍（实测正则调用 5.8k/s；3.12 用 PEP 669 `sys.monitoring` 为 80k/s，只慢 1.3 倍）→ 首屏 14.5s 膨胀到 ~240s，正好撞 `default_timeout=240`。修复：CI 在 3.10 上不传 `--cov`（用例全跑），覆盖率门槛保留在 3.12；`tests/test_app.py` 的版本 skip 已删除
- 首屏冷启动优化：`RuleBaselineExtractor._iter_matches()` 不再「每 token 一次 `re.finditer`」，改为 `str.find` + 手工词边界（CJK token 的 pattern 本来就是 `re.escape`，ASCII token 只多「前后非字母数字」断言，步进规则与 `finditer` 对齐）→ 全语料 4582 条（v1.3.1 时口径）抽取 **24.3s → 1.5s**（同机 3.12）；`tests/test_rule_baseline.py::test_iter_matches_equivalent_to_regex_reference` 用旧正则做参照逐位置比对，全语料输出逐条一致。同时 `src/app/app.py` 把 `load_core()` 拆成「轻核心（词表 + 抽取器）」+ `load_engine()`（TF-IDF / 差距分析，才 import sklearn，本机冷导入 4.5s），默认首屏「技能图谱」不再付 sklearn 开销 → AppTest 首屏 **32s → 3.9s**（本机；仅抽优化后是 8.8s）；新增 `scripts/bench_extract.py` 复现抽取耗时
- CI 失败可见性：失败用例写入 check-run 注解 + job summary，并上传 `pytest.log` 产物（无需登录 Actions 即可用 API 查看）
- 保活：`.github/workflows/keep-streamlit-alive.yml` 每 6 小时探测（cron `17 */6 * * *`，单步运行 + 20 分钟超时 + Playwright 缓存）

## 已知问题（诚实标注）
1. BERT-NER 弱标注无法替代人工标注（已恢复旧模型 exact 0.636，弱标注版 0.545 已弃用）
2. 华为 AI 岗位数据源受限：门户已枯竭（社招2/校招0），51job 第三方 AI 岗极少
3. 阿里招聘分散在业务集团、智谱招聘渠道未公开，尚未打通
4. DeepSeek（公司）详情接口 necromancer 加密未逆向，只抓列表
5. importance 频率≠价值（如「数据标注」高频低门槛），已用难度加权修正
6. 源 CSV 不含抓取时间，`crawl_time` / `last_seen_at` 用文件 mtime 近似；若重新下载但未重爬，时间会前移，需结合 `scripts/recrawl_all.py` 使用
7. ~~`ENGINEERING.UNITTEST` 的 aliases 含泛化词「测试」~~ **已修复（迭代 6）**：改用 `skip_extract: [测试]`，JD 命中 11.37% → 0.28%（339 → 13 条），importance 5→1，gold F1 三项不变（说明原命中不是金标真值，属纯口径噪声；「量化」同类问题 6.31% → 1.07%）

## 决策演进（关键）
1. SiameseUIE 零样本对抽象技能 F1=0 → 弃用，保留「规则基线 + BERT-NER」双路
2. 匹配评测「短技能名」太简单（都 0.975）→ 升级为「口语化句子」（体现 BGE 2.25 倍优势）
3. importance 人工标定 → 数据驱动（JD 需求频率）
4. 简历解析「正则优先」→「LLM 优先、正则兜底」（LLM 完整专业名更准确）
5. 弱标注扩 BERT-NER 失败 → 结论：需人工标注更多样本
6. 本地部署 → 支持云端：依赖分层（运行/重模型拆分）、清洗数据入库、secrets 优先、sys.path 兼容
7. 学习计划「只有 LLM 能给」→「规则版常驻 + LLM 增强」：规则路径确定性、可单测、无 key 也有产出；LLM 版只做个性化补充
8. CI 从「跑一遍 pytest」→「结构校验 + 覆盖率门槛 + 版本矩阵 + 指标回归 + nightly 全量」：指标阈值写进测试（容差 1~2pt），避免改词表后静默退化
9. 报告导出放在 `st.session_state` 而不是按钮块内：Streamlit `download_button` 点击会 rerun，按钮块消失会导致下载丢失

## 近期变更明细（自 activeContext 迁入，2026-11-13）


- **v1.6.0：隐私 / PII / 上传限制（2026-10-30，随 v1.6.0 发版）**：① 新增 `src/data/privacy.py`——上传前必须确认隐私说明，DeepSeek 增强单独 opt-in 且默认关闭；`mask_pii` 对外发文本强制隐藏邮箱、手机号、18 位身份证、16–19 位银行卡、微信/QQ、详细住址，并只发送前 6,000 字；② `validate_upload` / `validate_resume_text` / `parse_bytes(max_pages=...)` 限制 5 MB、PDF 30 页、文本 5 万字、DOCX 解压 50 MB，`.streamlit/config.toml` 设服务端 5 MB；③ 简历解析缓存从跨会话 `st.cache_data` 改为 `st.session_state`（SHA-256 键，最多 3 份），每会话最多 10 次简历 LLM；未同意时清除 `resume_text` / `resume_profile_cache`；④ LLM 返回的 email/phone 不再覆盖本地正则结果，联系方式只认本地；⑤ `docs/privacy.md` 完整说明 + 页面 `docs/privacy.md` 摘要版本 `2026-10-30`；测试 296→**310**。
- **迭代 8：数据新鲜度 + 来源健康（2026-10-30，随 v1.6.0 发版）**：① `merge_jobs.py` 用文件名映射写入 `source`、用源 CSV mtime 写入 `crawl_time`（此前所有岗位被写成 `local_csv` + 构建时间）；② 新增 `src/data/freshness.py`：`first_seen_at` 跨构建保留、`last_seen_at` 取源抓取时间、历史未出现 job_id 标记 `active=false`，状态落 `data/processed/job_freshness.json`；③ `build_dataset` 输出新字段并保持向后兼容；④ 差距报告下拉显示“N 天前更新”，新增「全部 / 近 7 天 / 近 30 天」筛选，超 30 天岗位提示“可能已下线”，简历 Top10 增加“更新”列；⑤ 新增 `src/data/source_health.py` + `scripts/source_health.py` 生成 `docs/source_health.md`（14 来源：岗位/公司/最新抓取/发布覆盖/零技能/超期/已消失/状态），CI main 分支重跑并 `git diff --exit-code` 防陈旧；⑥ 新增 `test_freshness.py` / `test_source_health.py` / `test_merge_jobs.py`，测试 285→**296**；重跑 `docs/metrics.md` 零 diff。
  - 诚实限制：源 CSV 本身不含抓取时间，`crawl_time` 用文件 mtime 近似；状态文件首次启用时 `first_seen_at` 以当前各源抓取时间为准，之后增量维护。
  - 新增 `data/processed/job_freshness.json` 为新鲜度状态文件（已加入 `.gitignore` 白名单），需与 `jobs.jsonl` 一起提交。

- **v1.5.0 已发布（2026-10-29，tag `v1.5.0`）**：把 v1.4.0 之后的 W18/W19 一并发版（`pyproject` 1.4.0→1.5.0、`docs/release-notes/v1.5.0.md`）——简历经历分类（work/internship/project/other）、岗位收藏夹（去重/上限 20/`?fav=`/JSON 导出）、Streamlit 缓存指纹修复（`086602a`/`d5b8936`）与收藏夹文案修复（`771084c`）。语料/指标保持 4240 条 / 79 家、161/161；测试 267→285（283 快测 + 2 slow）。发版后 main 与远程一致，tag 推送触发 Release 工作流。

- **收藏夹文案修复（2026-10-27）**：空收藏提示原先把 `?fav=…` 链接参数直接显示给用户（被当成乱码）；改为「收藏会保存在当前页面链接中，刷新或收藏书签都不会丢」，底部说明与按钮帮助同步去掉“链接参数”措辞；`test_app_runs_without_exception` 增加断言，收藏夹简介不得包含 `?fav`/`fav=`。提交 `771084c`，CI 绿，线上已验证新文案且无 `?fav`。
- **修复线上旧语料（2026-10-27）**：线上截图显示 4582 条 / 78 家（旧版），但页面已有迭代 7 的收藏夹 → 不是数据没构建，而是 `@st.cache_data` 缓存未随 `jobs.jsonl` 更新失效。`app.py` 新增 `_file_fingerprint()`（路径 + mtime_ns + size），给 `load_core` / `load_engine` / `load_jobs` / `extract_corpus` / `_recommendations` 的缓存加指纹参数；注意 Streamlit 会跳过下划线开头的参数，首版用 `_mtime_ns`/`_size` 时缓存键实际没变，已改为非下划线并在 `tests/test_app.py` 加缓存失效回归。测试 284→**285**；已推送 `086602a` 并线上验收 **4240 / 81**（旧版 4582 / 78），公司下拉含美团 / 滴滴 / 哔哩哔哩。

- **协作约定（2026-10-26）**：新增 `memory-bank/workingAgreements.md`，固化上下文与输出预算执行规则（单文件单次 ≤400 行 / 超过分页、命令输出过滤、里程碑落盘、新会话交接、不得为省 token 牺牲的例外），并在「重要模式与偏好」加入口，后续会话按此执行

- **迭代 7：求职闭环（经历分类 + 岗位收藏，2026-10-26）**：① 简历经历新增 `kind`（`work` / `internship` / `project` / `other`）——LLM 先判定，缺省时正则按章节标题（工作/实习/项目/教育）→ 角色关键词（实习/项目/工程师等）→ 组织关键词（公司/实验室/大学）推断，教育经历明确跳过；`ResumeProfile` 增加 `work_experiences` / `project_experiences` / `other_experiences`，简历页按类型分组展示，ATS 建议改为分别提示「缺工作/实习」与「缺项目」（全为 other 时不重复提示）。② 新增 `src/matcher/job_favorites.py`（纯函数）：按「公司 + 归一化标题」去重、上限 20、`toggle_favorite` / `remove_favorite` / `is_favorited`、`?fav=job_id,...` 编解码、按 job_id 从语料还原；`JobSuggestion` 增加 `job_id`。③ `app.py` 侧边栏新增跨页面「我的收藏」面板（列表 / 移除 / 导出 JSON），差距报告页与简历推荐 Top10 增加「⭐ 收藏该岗位」按钮，收藏写入 `st.query_params`（无后端存储，刷新/书签不丢），并给 `tests/test_app.py` 差距页补收藏回归。④ 新增 `tests/test_job_favorites.py`（9 用例）+ 经历分类/ATS 用例 + recommender job_id 用例，测试 267→**284**；语料与 `docs/metrics.md` 指标不变

- **v1.4.0 已发布（2026-10-26，tag `v1.4.0`）**：把 W11–W16 一并发版（`pyproject` 1.3.1→1.4.0、`docs/release-notes/v1.4.0.md`）。语料 4582→**4240 条 / 79 家**（哔哩哔哩 194 + 滴滴 387 + 美团 669），零技能 25.4%→**8.0%**，must 56.5%→**60.0%**（1.80 项/岗），覆盖仍 161/161，测试 203→**267**；preflight 体检工具化 + 3 个爬虫/探针并入本版。顺手修掉 README 目录结构两处过期数字（13 爬虫模块 / 14 数据源、267 用例）。发版后 main 与远程一致，tag 推送触发 Release 工作流

- **接入美团（已随 v1.4.0 发布）**：新增 `src/crawler/meituan.py`——`job.meituan.com` 是 Owl + ESM 移动端 SPA（入口 bundle 仅 7KB、无接口字符串），用 Playwright 抓 `/m/position` 的 XHR 才定位到 `official/mobile/job/getJobList`；接口**匿名公开**（无 token / 签名 / cookie），`list[]` 自带 `jobDuty` + `jobRequirement` 全文，社招 3231 条。三个坑：① 分页参数必须嵌在 `page` 对象里（PC 版同名接口收顶层 `pageNo` 且把 `pageSize` 锁死 20；移动版 `pageSize` 实测上限 1000、固定用 200，17 页抓完）；② `u_query_id` / `r_query_id` 是「本次查询」token，**整轮翻页必须复用**，每页换新会被当成新搜索、永远返回第 1 页（17 页只有 200 条唯一岗位，`totalCount` 仍是 3231）→ 爬虫按 job_id 去重并在「整页无新增」/「唯一条数 < total」时抛错；③ `jobShareType=2`（2326 条）虽免 token，但正文全空，固定用 `1`。技术类 681 条（零技能 6.0%、平均 6.7 项技能），零售 90.6% / 销售客服 97.0% / 职能 71.1% / 运营 48.1% / 产品 37.0% 零技能 → 默认只落「技术类」（`--all` 全量 3231）。体检预演全绿（零技能 21.4%、must +2.3pt），合并构建后语料 5163→4240 条 / 79 家（零技能 23.5%→8.0%，must 57.7%→60.0% / 1.80 项每岗、tf≥2 49.2%、覆盖仍 161/161）；`recalc_importance` 16 项微调（强化学习 4→5、计算机视觉 3→4、Spark 3→4、Kubernetes 4→3、GCP 3→2 等）；新增 `scripts/probe_meituan.py` + `tests/test_meituan.py`（17 用例，含 token 复用与分页失效），测试 250→267

- **接入滴滴（已随 v1.4.0 发布）**：新增 `src/crawler/didi.py`——`talent.didiglobal.com` 是 Vue SPA（入口 bundle 里没有 `/api` 字符串），用 Playwright 抓 XHR 才定位到 `recruit-portal-service/api/job/front/list`；接口**公开无鉴权**（无 token / 无签名），`items[]` 自带 `jobDuty` + `jobQualification` 全文，社招 1081 条。**`size` 上限 100**（传 200 返回 `meta.code=10039`「拦截返回」+ `data=null`，HTTP 仍 200）→ 爬虫校验业务码并对「空页但只拿到 N/total」显式抛错。全站技术类 423 条（零技能 11.8%、平均 5.3 项技能），运营 53.7% / 产品 65.6% / 安全 75.0% 零技能 → 默认只落「技术」（`--all` 全量 1081）。校招在 Moka（`/api/outer/ats-apply/website/jobs` 返回 AES 密文）未接入。体检预演全绿（零技能 23.4%、must +0.3pt），合并构建后语料 4776→5163 条 / 80 家（零技能 24.4%→23.5%，must 57.5%→57.7% / 1.69 项每岗、tf≥2 45.7%、覆盖仍 161/161）；`recalc_importance` 6 项微调（计算机视觉 4→3、特征工程 1→2、Elasticsearch 2→3、Function Calling 3→4、DeepSeek 2→1、偏好对齐 3→2）；新增 `scripts/probe_didi.py` + `tests/test_didi.py`（14 用例，含分页拦截与类别过滤），测试 236→250

- **接入哔哩哔哩（已随 v1.4.0 发布）**：新增 `src/crawler/bilibili.py`——`jobs.bilibili.com` 岗位列表 POST 需要 `X-AppKey: ops.ehr-api.auth` + `X-CSRF`，token 由 `api/auth/apply/csrf/token` **匿名**签发（无需登录/验证码），过期返回 `code=-3` 自动刷新重试一次；社招（`/api/srs/...`，87 条）+ 校招（`/api/campus/...`，117 条）共抓 877 条，响应自带 `positionDescription` 全文 JD。全站 876 条可用岗位中技术类 184（零技能 2.2%）+ AI类 20（0%），其余运营/内容/设计岗 42%~82% 零技能 → 爬虫默认只落 `技术类 + AI类`（`--all` 保留全站）。体检预演全绿（零技能 24.4%、must +1.0pt），合并构建后语料 4582→4776 条 / 79 家，零技能 25.4%→24.4%，must 56.5%→57.5%（1.66 项/岗；句内 5227 / 章节 896 / 兜底 1804），tf≥2 45.3%，技能覆盖仍 161/161；`recalc_importance` 6 项微调（Go 4→5、Scala 1→2、模型部署 1→2、思维链 2→1、Embedding 1→2、偏好对齐 2→3）；新增 `tests/test_bilibili.py`（14 用例，含 CSRF 重试与类别过滤），测试 222→236

- **数据扩充工具化（已随 v1.4.0 发布）**：新增 `scripts/preflight_new_source.py`（只读体检，~2s，FAIL→退出码 1）：模拟 `merge_jobs`/`build_dataset` 的合并与去重后，输出结构清洗、job_id 冲突、正文跨源重复（含「新源在前/在后」两种丢行数）、公司写法分裂、新源零技能率、合并后零技能占比（20%~28%）、技能覆盖（≥159）、must 占比偏移（±3pt）与自带 skills 列的词表缺口；现有语料自检精确复现当期货架口径（接入哔哩哔哩前为 4582/78/1162/160/56.5%/1.49 项每岗/句内 4830·章节 175·兜底 1804）。新增 `memory-bank/dataOnboarding.md`（SOP + 四处常量同步清单 + 五个静默坑 + 基线 + 自检清单）；新增 `tests/test_preflight_new_source.py`（9 用例），测试 213→222

- **迭代 6（已随 v1.4.0 发布）**：`ENGINEERING.UNITTEST` 收紧（`skip_extract: [测试]`）：JD 命中 339 条（11.37%）→ 13 条（0.28%），其中 508 条原本只靠裸「测试」（A/B 测试、渗透测试、性能测试、测试团队）；`recalc_importance` 5→1，gold F1 三项零变化（0.9565 / 0.9011 / 0.9123）。连带指标：零技能 1104→1162（25.4%）、代理 98.1%→97.9%（1138 条，中位 3）、must 56.8%→56.5%（1.49 项/岗；句内 4830 / 章节 175 / 兜底 1804）、tf≥2 岗位 43.9%。学习路径新增「已学进度」：`build_learning_path(..., learned=...)` 跳过已掌握技能并视为已具备先修（`path.skipped` 记录），页面差距报告改为 session 渲染（勾选即时重排、报告不再因 rerun 消失），AI 解读按「岗位+技能」缓存；测试 207→213

- **迭代 5（已随 v1.4.0 发布）**：README 界面预览新增「公司×Top12 技能矩阵」「多岗对比初始界面」两张区域截图并重写介绍；`demand_matrix` 行序改为 JD 数降序（同数量按名称），避免 1~2 条 JD 的小公司以 0%/100% 占满首屏，新增 `test_matrix_companies_sorted_by_job_count_desc`；按 `docs/metrics.md` 统一校正文档数字（零技能 1104 / 24.1%、代理 98.1% / 中位 3、must 56.8% / 1.50、PROJECT_REPORT 4582/78/161/207、techContext 8→11 源）；测试 207

1. 迭代 3（功能 + 评测/CI）：
   - 功能：`learning_path`（规则版学习路径：P0/P1/P2 三阶段、先修拓扑排序、难度→学时 2/4/8/16/24h、周数向上取整；先修若落在后续阶段自动提前并给 `prereq_note`）、`report_export`（Markdown + docx，`safe_filename` 清洗；报告写 `st.session_state` 以躲过 download_button 的 rerun）、`job_compare`（多岗匹配度/P0 数/共性缺口/独有缺口/优先投递）、`skill_stats`（公司×Top12 技能矩阵，Streamlit ProgressColumn 呈现，未引入 matplotlib）、`resume_advice`（简历原文命中 → 改写要点；未命中 → 小项目建议；数字全用 XXX 占位符）、`job_recommender`（「公司+标题」去重 + must/nice 加权 + Top10 + 最该补）、`strength_profile`（类别需求加权覆盖率 + 最大短板）
   - 页面：简历页新增技能画像 + Top10 岗位；差距页新增「分析模式」单岗/多岗切换、简历补强建议、规则学习路径、导出按钮；图谱页新增公司×Top12 技能表
   - 评测：`test_extraction_baseline`（F1 test 0.9565 / 全量 0.9123，容差 1pt）、`test_matcher_baseline`（Recall@5 0.975/0.22，容差 2pt）、`test_dataset_snapshot`（5163/80/4988；slow 用例校验 161/161 覆盖与零技能占比）、`test_validate_kb`
   - 工程：`scripts/eval_all.py` → `docs/metrics.md`（无时间戳、可 diff，CI main 校验未过期）、`scripts/validate_kb.py`、CI 覆盖率门槛 55% + 3.10/3.12 矩阵 + pip 缓存 + concurrency、`.github/workflows/nightly.yml` 跑含 slow 的全量；测试 131→201（当前 213：211 快测 + 2 slow），全量约 40s
   - 首屏冷启动优化：`rule_baseline._iter_matches()` 用 `str.find` + 手工词边界替代「每 token 一次 `re.finditer`」（全语料 4582 条 24.3s → 1.5s，逐条输出一致，`test_iter_matches_equivalent_to_regex_reference` 以旧正则作参照锁死语义）；`app.load_core()` 拆成轻核心（词表 + 抽取器）与 `load_engine()`（TF-IDF/差距分析，才 import sklearn，本机冷导入 4.5s），默认首屏不再付该开销；本机 AppTest 首屏 32s → 3.9s；`scripts/bench_extract.py` 可复现
   - 发布 v1.3.0（Release「v1.3.0 求职闭环与评测加固」，正文 `docs/release-notes/v1.3.0.md`，由 push tag 的 `release.yml` 自动创建）
   - 发布 v1.3.1（补丁：首屏冷启动 32s→3.9s、抽取 24.3s→1.5s、3.10 恢复跑全量且不再撞 240s 超时，测试 201→203；正文 `docs/release-notes/v1.3.1.md`，push tag 后由 `release.yml` 自动建 Release）
   - v1.3.1 tag 重打一次以并入「版本元数据对齐」提交：`pyproject version 0.1.0 → 1.3.1`、README 动态 Release 徽章 + 「版本与发布」章节 + W10、`docs/RELEASING.md`、`tests/test_release_metadata.py`；`release.yml` 走 `gh release edit --draft=false` 更新已存在的 Release
   - 首次推 CI 暴露三处环境依赖并已修复：① `test_dataset_snapshot` 读 `data/processed/build_stats.json`，而 `data/processed/` 在 .gitignore 里（只有 jobs.jsonl 强制入库）→ 改为「常量必校验 + stats 存在时交叉校验」；② AppTest 默认 `default_timeout=60` 不够冷启动全语料抽取 → 提到 240s；③ 3.10 runner 上首个 AppTest 240s 超时的**真因是覆盖率追踪而非 AppTest 挂起**：`pytest --cov` 在 3.10 用 `sys.settrace`，把首屏约 160 万次 Python 层 `re.finditer` 放慢约 15 倍（实测 5.8k/s；3.12 的 PEP 669 `sys.monitoring` 为 80k/s，仅慢 1.3 倍），首屏 14.5s → ~240s。修复：CI 在 3.10 上只跑用例不传 `--cov`（含 AppTest，全套 88s），覆盖率门槛保留 3.12；`tests/test_app.py` 的版本 skip 已删除。CI 失败用例现在写进 check-run 注解 + job summary（无需登录即可用 API 查看）

2. 迭代 2（KB 内容补全）：`skill_taxonomy` 147→161 —— 新增 16 项 JD 高频缺失技能（视觉语言模型 5.87%、Function Calling 4.60%、MCP 2.75%、视频生成 2.58%、扩散模型 2.36%、偏好对齐 1.70%、昇腾 1.70%、长上下文 1.16%、DeepSeek 1.05%、Qwen/Llama/GLM/世界模型/具身智能/LangGraph/Dify），合并 2 个零命中冗余项（文本向量化→Embedding、华为云→云计算）并保留别名；`learning_resources` 11→106 项（Top 80 需求技能覆盖 77）；新增 `Skill.skip_extract` 把「解析侧词表」与「抽取侧词表」分离，修正裸「量化」误匹配（6.31%→1.07%，importance 4→2，简历输入「量化」仍解析为模型量化）；实测 161/161 技能可命中（仅「联邦学习」未出现），全语料抽取 11.0s；新增 `tests/test_learning_resources.py`（6 用例）与词表/抽取回归，测试 122→131

3. 保活失败修复（实测定位）：主页在「醒着」和「休眠」时都返回同一份前端 HTML 壳（约 9.7 KB，`gone to sleep` 由 JS 渲染），原脚本 `looks_sleeping(home.text)` 恒为 False；且唤醒后只等「body 文本 > 50 字」（休眠页本身就有 193 字）→ 立即误判成功、复检 `/~/+/_stcore/health` 仍 400，于是 GitHub Actions 每 6 小时必红、应用长期休眠。改为以 health 为唯一判据（就绪 200 纯文本 `ok` / 休眠 400 空 body），Playwright 点「Yes, get this app back up!」后**轮询 health 直到 ok**（冷启动实测 262 秒、期间整页白屏），健康时也建立一次真实会话重置闲置计时；workflow 合并为单步 + `timeout-minutes: 20` + Playwright 浏览器缓存 + cron 改 `17 */6 * * *` 错峰；新增 6 个伪造响应/纯函数测试（102→108）
4. 新增岗位标题过滤器：`src/data/job_filter.py` 黑名单（土木/建筑/道路桥梁/施工/监理/结构工程师等 34 词）+ 白名单（AI/算法/大模型/数据等 31 词）保护「建筑智能化 AI」「模型结构优化」这类真 AI 岗；只按标题判、不做正文过滤（正文「桥梁」的 25 条全是「业务与技术之间的桥梁」比喻）；`configs/dataset.yaml` 增加 `cleaning.title_filter` 开关与词表覆盖，`build_dataset` 接入并输出 `dropped_offtopic` / `offtopic_samples`；重建语料 4586→4582（剔除 包装结构工程师 / 电池系统结构工程师 / 暖通工程师 / 建筑设计管理），`recalc_importance` 后 147 技能分档零变化；新增 `tests/test_job_filter.py`（7 用例）
5. 差距报告「AI 解读」改为简历专业驱动：`page_resume` 解析后写入 `st.session_state["user_majors"]`，`page_gap` 读取并透传 `interpret_report(user_majors=...)`；`report_interpreter` 新增 `_MAJOR_HINT_RULES`（计算机 / 数理统计 / 自动化电子 / 土木工程 / 经管 / 生医化 / 人文 7 类 + 通用兜底）按专业名生成迁移建议，无专业时 tips 为空且前端不展示；prompt 增加「用户专业」段并禁止编造；顺带修复差距页循环变量覆盖 `label` 导致 `target_job` 被传成「P2 可选」的 bug
6. 移除「道桥背景迁移」能力（用户反馈多为非道桥背景）：删除 `data/kb/transfer_map.yaml` + `scripts/demo_background.py`；`SkillGapAnalyzer` 去掉 `transfer_map` 参数、`detect_background()` 与 `GapItem.transfer_hint`；报告解读 prompt / 兜底模板 / 简历匹配页 / 差距报告页全部改为中性表述；同步清理 README、PROJECT_REPORT、memory-bank 与简历专业识别词表
7. 小红书爬虫 + 重要度重算：探查 job.xiaohongshu.com（SPA）→ 定位 `websiterecruit/position/pageQueryPosition`（社招/校招同接口，`x-s` 签名未强制校验）→ requests 直连翻页，社招 864 + 校招 508，清洗后 1284 条完整 JD，数据 3302→4586 条 / 78 家；新增 `tests/test_xiaohongshu.py`（10 用例）；随后按 4586 条语料重跑 `recalc_importance.py`（147 技能：9 升 34 降，Top 大模型 36.2% / Python 36.0% / 智能体 8.0%），同步 `test_skillkb` / `test_gap_analyzer` 分档断言
8. Streamlit 云端保活：`scripts/keepalive_app.py`（HTTP 探测 `/~/+/_stcore/health`，失败则 Playwright 真实打开唤醒）+ `.github/workflows/keep-streamlit-alive.yml`（每 6 小时 cron + 手动触发）+ 下载社区 `scripts/keepalive.sh`（已预置应用地址）+ `.gitattributes` 强制 `.sh` 用 LF + 7 个纯函数测试
9. 简历解析优化：工作经历细粒度（职责/量化成果/技术栈）+ 修复 work_years 正则 bug（「2023 年毕业」不再误识别为 23 年经验）+ 利用 LLM skills 补充技能抽取 + ATS 建议增强（姓名/经历完整性/量化）
10. BERT-NER 旧模型恢复：restore_ner.py 从 bert-base-chinese 重训，exact 0.545→0.636 / overlap 0.909
11. 快手爬虫：社招（逆向 sign HMAC-SHA256）+ 校招（POST 无 sign），数据 1878→3302 条 / 77 家
12. DeepSeek 详情补充：33 条列表升级为完整 JD（平均 1267 字）
13. LLM 生成式报告解读 + 学习计划（report_interpreter，LLM 优先/模板兜底）+ 修复 _get_api_key 占位符 bug（环境变量优先 + 过滤占位符）
14. GitHub 发行：Release v1.0.0 + GitHub Actions CI（66 测试绿）+ 徽章 + 在线体验链接 + 分享图/宣传文案
15. README 三页面使用截图（docs/images/：技能图谱/简历匹配/差距报告）+ MIT License
16. SSH 配置 + 推送到 GitHub（ed25519 key + `~/.ssh/config` + 公钥，main 与远程一致）
17. 拉取远程「Added Dev Container Folder」提交（`.devcontainer/devcontainer.json`）
18. 云端部署 sys.path 兼容修复（streamlit run 时项目根目录不在 sys.path）
19. 云端部署准备（精简依赖 + 数据入库 + Streamlit secrets 支持）
20. 简历解析 LLM 增强（DeepSeek，验证通过）+ 合并策略 LLM 优先
21. 简历结构化解析（正则）+ ATS 改进建议
22. BERT-NER 弱标注扩充实验（诚实负面结果：exact 0.545 / overlap 0.909）
23. 匹配评测升级：口语化简历句子→技能（BGE 0.54 vs TF-IDF 0.24）
24. 技能行业重要度数据化（基于 1878 条 JD 需求频率）
25. 新增 Kimi（Moka）+ MiniMax（飞书）爬虫
26. 差距报告增加重要度/难度/优先补充建议，卡片式 UI
27. 岗位下拉显示部门+发布时间、多关键词模糊搜索、技能图谱公司筛选
28. 迭代 1 缺陷修复：must/nice 改为 JD 原文三级判定（`src/matcher/jd_requirements.py`：句内触发词 → 章节标题 → 全行业占比兜底），修复「需求占比 ≥ 0.4 恒不成立 → P0 恒空」；零技能岗位（1085 条 / 23.7%）改用同公司相似岗位代理（`src/matcher/job_neighbors.py`，覆盖 98.7%）并在页面标注来源；匹配度加权加入岗位内 `1 + ln tf`；`rule_baseline.extract()` 单次扫描同时产出 span 与词频；简历结构化解析按文本 `st.cache_data` 缓存，DeepSeek 超时 90s→25s 并重试一次；测试 108 → 122（新增 `test_jd_requirements.py` / `test_job_neighbors.py` / AppTest 差距页交互）

