# 上下文与输出预算（Working Agreements）

> 只管「读多少 / 输出多长 / 何时落盘」。上下文治理（折叠、任务书、交接）见 `.clinerules/context-governance.md`。

## 读取预算

| 场景 | 规则 |
|---|---|
| 单文件 | 单次 ≤ 400 行；超过用 `start_line` / `end_line` 分页 |
| 多文件并行 | 一轮合计 ≤ 1500 行；只读相关章节 |
| 已知位置 | 先 `search_codebase` / `Select-String` 定位，不整文件读完再找 |
| 命令输出 | 加过滤（`Select-Object -Last N`、`Select-String`、`git --no-pager diff --stat`） |
| 重复读取 | 同一文件不重复整读；复核只看改动区间 |

## 输出预算

- 先落盘再汇报：回复只给路径 + 关键片段，不贴整文件。
- 按「结论 → 改动 → 验证 → 风险/下一步」组织，不复述工具输出。
- 长日志只摘关键行（失败用例、数字、错误码）。

## 落盘位置

| 内容 | 文件 |
|---|---|
| 当前状态与下一步 | `memory-bank/activeContext.md` |
| 已完成事项与量化指标 | `memory-bank/progress.md` |
| 技术决策与实现模式 | `memory-bank/systemPatterns.md` |
| 技术栈 / 命令 / 约束 | `memory-bank/techContext.md` |
| 数据接入 SOP | `memory-bank/dataOnboarding.md` |

触发点：里程碑完成 / 提交前 / 上下文约 60% / 任务切换 / 发现新口径或坑。

## 例外（不得为省预算牺牲）

- 安全、密钥、权限相关；
- 测试基线、语料口径、版本元数据（测试数、语料规模、`docs/metrics.md`）；
- 数据删除 / 覆盖 / 迁移等不可逆操作；
- 用户明确要求「完整检查 / 全量读取」。

## 新会话

只读 `memory-bank/activeContext.md` + `git log -1` 与工作区状态，不回放长对话。
