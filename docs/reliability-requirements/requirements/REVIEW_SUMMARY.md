# 可靠性需求文档审核汇总

> 版本：v1.0 | 日期：2026-03-23  
> 范围：`docs/reliability-requirements/requirements`（REQ-001～005、`00_requirements_overview.md`）与 `docs/reliability-requirements/analysis/07_reliability_integration_audit.md` 的对照结论

---

## 1. 文档来源

| 文档 | 角色 |
|------|------|
| `analysis/07_reliability_integration_audit.md` | 审计根因与待修复项（§4.1～§4.4、§7） |
| `requirements/00_requirements_overview.md` | 需求总览、依赖、阶段交付 |
| `requirements/REQ-001`～`REQ-005` | 分项需求（TDD 结构） |
| `requirements/README.md` | 完成报告与测试统计 |

---

## 2. 总体结论

- **拆分与映射**：审计问题 → REQ-001～005 的对应关系**正确**，P0/P1/P2 与依赖图**可执行**。
- **结构**：问题描述 → 验收标准 → 测试用例 → 实现要点**完整**，可作为开发与测试输入。
- **待办**：需修正 **1 处与代码事实不符** 的表述；其余为**术语统一、边界澄清、增强用例**类改进。

---

## 3. 必须修正（与当前实现不一致）

### 3.1 REQ-001：Session 持久化位置

- **现状（代码）**：`SessionMonitor` 使用 **`.staging/session_registry.json`** 作为会话注册表，**不是** `workflow_state.json`。
- **风险**：若 REQ-001 的 AC/验收或测试用例预期写「session 写入 `workflow_state.json`」，会导致**实现与验收标准冲突**。
- **处理**：统一改为 **`session_registry.json`**；若确需迁到 `workflow_state`，须单独立需求说明**迁移/双写策略**。

---

## 4. 两次独立审核的共识项

以下在多轮审核中均被指出，建议纳入修订稿：

| 主题 | 说明 |
|------|------|
| **REQ-002 命令/术语** | 与 REQ-001 统一（如 `session-register`），避免与 `sessions_spawn` 等 OpenClaw 概念混用导致测试无法执行 |
| **REQ-003 / REQ-004 边界** | REQ-003：**CLI、入口、approve 集成、调用现有方法**；REQ-004：**`advance_phase` 内部字段写入与一致性**（避免两处 §4.2 重复定义同一套实现细节） |
| **REQ-003 阶段规则** | 除正常 `PHASE_TRANSITIONS` 外，补充：**失败是否允许回退、是否允许跳过、是否 `--force`**（与真实阶段名 discovery/requirement/… 一致） |
| **REQ-001 状态机** | 明确 **STUCK → RUNNING / COMPLETED / FAILED** 的**触发条件**（人工 CLI、超时、重试策略等） |
| **REQ-004 异常与恢复** | 补充写入失败后的**重试/恢复**场景（如权限修复后再次 `phase-advance`） |
| **REQ-005 错误码** | 各 REQ 自定义错误码时，**统一分配区间**（如按 Session / Retry / Phase / State 分段），避免冲突 |

---

## 5. 可选增强（非阻塞发布）

- **集成测试小节**：在总览或各 REQ 增加 IT-001、IT-002 等跨 REQ 场景（与 `00_requirements_overview` §6 呼应）。
- **性能基线**：明确环境（CPU/内存/磁盘）与数据规模（session/checkpoint 数量），再引用「响应时间小于 500ms」等指标。
- **数据迁移**：REQ-004 涉及 `workflow_state` 字段时，说明**旧文件缺字段**时的初始化策略（与 `_load_state` 自愈逻辑对齐）。
- **实现路径说明**：审计 §5.4 指出「硬约束」不一定等于 **CLI**；需求中可增加**「或经批准的等效自动化调用（须可审计）」**，避免与 OpenClaw 包装层方案冲突。
- **`advance_phase` 与 checkpoint**：代码中 checkpoint 与 `review_result` 等条件相关；需求需写明**何时写 checkpoint**，避免实现争议。

---

## 6. 与审计文档 §3「已修复」的关系

以下问题**已在代码中修复**，**不应**再作为 REQ-001～005 的交付范围（总览 §5 已正确排除）：

- §3.1 `artifacts` 与物理路径双重失效  
- §3.2 `discovery` 阶段 `docs/reviews` 路径错误  

---

## 7. 修订优先级建议

| 优先级 | 动作 |
|--------|------|
| **P0** | 修正 REQ-001 中 session 落盘为 `session_registry.json` |
| **P1** | 统一 REQ-002 命令名、划清 REQ-003/004 边界、补全错误码分区表 |
| **P2** | 阶段异常路径、STUCK 转换规则、REQ-004 写入失败恢复、集成/性能/迁移章节 |

---

## 8. 维护说明

本文档为**审核结论汇总**，不替代各 REQ 正文。REQ 更新后，请同步检查本节是否仍成立。

---

_版本: v1.0 | 日期: 2026-03-23_
