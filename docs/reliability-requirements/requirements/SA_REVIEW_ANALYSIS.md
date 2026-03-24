# SA 审核意见分析与执行报告

> 审核人：SA（项目架构师） | 日期：2026-03-23  
> 审核对象：`REVIEW_SUMMARY.md` 中的全部审核意见（P0/P1/P2）

---

## 修订执行记录（v3）

> v3 在 v2 基础上补充 **P0**（对应 `REVIEW_SUMMARY.md` §3），与 §4（P1）、§5（P2）形成完整闭环。

### P0 必须修正（与当前代码一致）

#### 0. REQ-001：Session 持久化位置 ✅

**对应**：`REVIEW_SUMMARY.md` §3.1

**修改文件**：`REQ-001_session_monitor_cli_integration.md`

**修改内容**：
- 验收标准与测试用例中，session 注册信息落盘统一为 **`.staging/session_registry.json`**（与 `SessionMonitor` 实现一致）
- **不再**将 session 列表写入 `workflow_state.json` 作为验收依据；若未来迁移，须单独需求说明双写/迁移策略

---

### P1 必须修改

#### 1. REQ-002 命令/术语统一 ✅

**修改文件**：`REQ-002_retry_dispatcher_cli_integration.md`

**修改内容**：
- 在文档开头新增 §0「术语约定」
- 统一使用 `session-register`（与 REQ-001 一致）
- 明确区分 `session-register`（PM CLI）与 `sessions_spawn`（OpenClaw 平台层）
- 说明两者关系：`retry-prepare --auto-dispatch` 内部调用 `sessions_spawn`

#### 2. REQ-003/004 边界划清 ✅

**修改文件**：`REQ-003_advance_phase_workflow_integration.md`、`REQ-004_workflow_state_fields_write_completion.md`

**修改内容**：
- REQ-003 文档头部添加边界说明：聚焦 CLI 入口、approve 集成、调用现有方法
- REQ-004 文档头部添加边界说明：聚焦 advance_phase 内部字段写入与一致性
- REQ-003 §4.4~§4.5（数据结构、Checkpoint 格式）合并为交叉引用，指向 REQ-004 §4.1~§4.5
- REQ-003 §4.2 中 `advance_phase()` 调用处添加注释，说明内部写入由 REQ-004 负责
- 重新编号 REQ-003 的 §4.6（原 §4.7）集成点

#### 3. 错误码分区 ✅

**修改文件**：`REQ-005_documentation_code_consistency.md`、`REQ-001_session_monitor_cli_integration.md`

**修改内容**：
- REQ-005 §4.3 错误码文档重写，新增错误码分区规范：
  - 通用 (0-9)、Session (10-19)、Retry (20-29)、Phase (30-39)、State (40-49)、文档 (50-59)
- REQ-001 §4.5 错误码更新为新分区编号（10/11/12 替代原 2/3/4）

### P2 建议修改

#### 4. REQ-003 阶段规则 ✅

**修改文件**：`REQ-003_advance_phase_workflow_integration.md`

**修改内容**：
- 新增 §4.3.1「阶段异常规则」
- 补充 PHASES 列表，加入 `requirement` 阶段（与 SKILL.md 一致）
- 定义回退、跳过、强制推进的默认行为和 `--force` 行为
- 新增 `--reason` 参数说明（配合 `--force` 使用）
- 所有 `--force` 操作须记录到 checkpoint context

#### 5. REQ-001 STUCK 转换规则 ✅

**修改文件**：`REQ-001_session_monitor_cli_integration.md`

**修改内容**：
- §4.3 状态机补充 STUCK 的 3 个目标转换（COMPLETED/FAILED/RUNNING）
- 新增「STUCK 转换触发条件」表格，明确每种转换的触发方式
- 明确 STUCK 不会自动解除，必须人工介入
- 说明 STUCK + 重试的间接处理路径

#### 6. REQ-004 异常与恢复 ✅

**修改文件**：`REQ-004_workflow_state_fields_write_completion.md`

**修改内容**：
- 新增 §4.6「写入失败后的重试与恢复」
- 定义 5 种失败类型的处理策略（权限/磁盘/并发/序列化/中断）
- 并发冲突自动重试 3 次，其他类型提供恢复指引
- 新增 `advance_phase_with_recovery()` 恢复流程代码

#### 7. 集成测试场景 ✅

**修改文件**：`00_requirements_overview.md`

**修改内容**：
- 新增 §6.4，定义 5 个跨 REQ 集成测试场景：
  - IT-001: Session 失败 → 自动重派（REQ-001+002）
  - IT-002: Session 完成 → 阶段推进 → 状态写入（REQ-001+003+004）
  - IT-003: Approve 通过 → 自动阶段推进（REQ-003+004）
  - IT-004: 写入失败恢复后重新推进（REQ-003+004）
  - IT-005: STUCK session 人工干预全流程（REQ-001+002）

#### 8. 性能基线 ✅

**修改文件**：`00_requirements_overview.md`

**修改内容**：
- 新增 §6.5「性能基线」
- 明确测试环境（2核/4GB/SSD/Ubuntu 22.04+）
- 明确数据规模和各操作的性能指标

#### 9. 数据迁移 ✅

**修改文件**：`REQ-004_workflow_state_fields_write_completion.md`

**修改内容**：
- 新增 §4.7「旧文件数据迁移策略」
- 定义 6 个缺失字段的默认值和迁移时机
- 新增 `_migrate_state()` 自动迁移代码
- 迁移为静默执行，首次加载时补全

#### 10. 实现路径说明 ✅

**修改文件**：`00_requirements_overview.md`

**修改内容**：
- 新增 §6.6「实现路径说明」
- 说明 CLI 为主要路径，同时支持「经批准的等效自动化调用（须可审计）」
- 明确审计要求：调用者、参数、时间戳、结果

#### 11. advance_phase 与 checkpoint 时机 ✅

**修改文件**：`REQ-003_advance_phase_workflow_integration.md`

**修改内容**：
- §4.4 新增 checkpoint 写入时机说明：
  - 在所有字段验证通过后、写入 workflow_state.json 之前创建 checkpoint
  - checkpoint 随同字段一起原子写入
  - 写入失败则 checkpoint 不生效（由 REQ-004 处理恢复）

---

## 修订文件清单

| 文件 | 修改类型 | 涉及审核项 |
|------|---------|-----------|
| `REQ-001_session_monitor_cli_integration.md` | P0：`session_registry.json`；P1：错误码分区；P2：STUCK 规则 | P0, P1-3, P2-5 |
| `REQ-002_retry_dispatcher_cli_integration.md` | 新增术语约定章节 | P1-1 |
| `REQ-003_advance_phase_workflow_integration.md` | 边界说明、阶段规则、checkpoint 时机、去重交叉引用 | P1-2, P2-4, P2-11 |
| `REQ-004_workflow_state_fields_write_completion.md` | 边界说明、异常恢复、数据迁移；§4.8 与 REQ-003 集成（避免重复 §4.6 编号） | P1-2, P2-6, P2-9 |
| `REQ-005_documentation_code_consistency.md` | 错误码分区重写；TC-004 示例与 Session 错误码 10 对齐 | P1-3 |
| `00_requirements_overview.md` | 集成测试、性能基线、实现路径 | P2-7, P2-8, P2-10 |

---

_版本: v3.0 | 日期: 2026-03-23 | 状态: `REVIEW_SUMMARY.md` §3～§5 审核意见均已落实（含 P0 session_registry）_
