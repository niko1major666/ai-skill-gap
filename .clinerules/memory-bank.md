# Memory Bank（本仓库读写约定）

**读（按需，不整目录）**

1. 开始任务先读 `memory-bank/activeContext.md`（现状 + 下一步）和 `memory-bank/progress.md` 的「量化指标（当前）」表。
2. 只在相关时再读：`techContext.md`（命令/依赖）、`systemPatterns.md`（架构/实现模式）、
   `dataOnboarding.md`（加数据源 SOP）、`lessons.md`（踩坑）。
3. 数字以 `docs/metrics.md` / `docs/source_health.md` 为准；memory-bank 只作线索，过期必须复核。

**写（触发即更新）**

- 里程碑（功能 / 修复 / 发版 / 数据接入）完成后、提交前、口径或指标变化时：
  更新 `activeContext.md`（当前焦点 + 下一步）与 `progress.md`（已完成 + 指标表）。
- 写「结论 + 数字 + 文件路径 + 下一步」，不写过程。

**不要**

- 不要每个任务通读全部 memory-bank 文件（旧版「MUST read ALL」已废弃）。
- 输出/读取预算见 `memory-bank/workingAgreements.md`；上下文治理见 `.clinerules/context-governance.md`。
