# 可靠性集成需求总览

> 版本：v1.0 | 日期：2026-03-23 | 基于审计文档：[07_reliability_integration_audit.md](../analysis/07_reliability_integration_audit.md)

---

## 1. 需求列表

### P0 - 必须修复（核心功能失效）

| 编号 | 标题 | 优先级 | 依赖 | 状态 |
|-----|------|-------|------|------|
| REQ-001 | SessionMonitor CLI 集成 | P0 | 无 | 待开发 |
| REQ-002 | RetryDispatcher CLI 集成 | P0 | REQ-001 | 待开发 |

### P1 - 建议修复（功能不完整）

| 编号 | 标题 | 优先级 | 依赖 | 状态 |
|-----|------|-------|------|------|
| REQ-003 | advance_phase() 工作流集成 | P1 | REQ-001 | 待开发 |
| REQ-004 | workflow_state 新字段写入完善 | P1 | REQ-003 | 待开发 |

### P2 - 可选优化

| 编号 | 标题 | 优先级 | 依赖 | 状态 |
|-----|------|-------|------|------|
| REQ-005 | 文档与代码一致性 | P2 | REQ-001, REQ-002, REQ-003 | 待开发 |

---

## 2. 依赖关系图

```
REQ-001 (SessionMonitor CLI)
   ↓
REQ-002 (RetryDispatcher CLI) ──→ REQ-003 (advance_phase 集成)
                                        ↓
                                   REQ-004 (workflow_state 字段)
                                        ↓
                                   REQ-005 (文档一致性)
```

**说明**：
- REQ-002 依赖 REQ-001：重派机制需要先有 session 注册和状态追踪
- REQ-003 依赖 REQ-001：阶段推进需要 session 生命周期支持
- REQ-004 依赖 REQ-003：字段写入依赖 advance_phase() 被调用
- REQ-005 依赖所有功能需求：文档需要反映最终实现

---

## 3. 交付顺序建议

### 阶段 1：Session 生命周期管理（1-2 周）

**目标**：恢复 session 追踪能力

- **交付物**：REQ-001
- **验收标准**：
  - PM 可以通过 CLI 注册子任务
  - PM 可以通过 CLI 更新子任务状态
  - PM 可以通过 CLI 标记任务完成/失败
  - `status` 命令能看到正确的 session 状态

### 阶段 2：失败重派机制（1 周）

**目标**：恢复自动重试能力

- **交付物**：REQ-002
- **验收标准**：
  - 失败任务可以被分类
  - 可重试任务能够自动重派
  - 不可重试任务生成人工通知
- **前置条件**：阶段 1 完成

### 阶段 3：状态恢复机制（1 周）

**目标**：完整的状态流转和恢复

- **交付物**：REQ-003, REQ-004
- **验收标准**：
  - 阶段推进自动记录 checkpoint
  - workflow_state.json 字段正确更新
  - PM 中断后可以恢复状态
- **前置条件**：阶段 1 完成

### 阶段 4：文档完善（0.5 周）

**目标**：文档与代码一致

- **交付物**：REQ-005
- **验收标准**：
  - SKILL.md 反映实际 CLI 命令
  - CLI 命令速查表完整
  - 协议与实现一致
- **前置条件**：阶段 1-3 完成

---

## 4. 风险总结

| 需求 | 主要风险 | 缓解措施 |
|-----|---------|---------|
| REQ-001 | PM (LLM) 可能忘记调用新 CLI | 添加硬性检查点、增加提醒机制 |
| REQ-002 | 重派逻辑可能进入死循环 | 添加重试次数限制、指数退避 |
| REQ-003 | 阶段推进时机难以确定 | 明确触发条件、增加人工确认 |
| REQ-004 | 字段写入可能与现有流程冲突 | 充分测试、渐进式迁移 |
| REQ-005 | 文档更新滞后于代码变更 | 将文档更新纳入 Definition of Done |

---

## 5. 审计问题映射

本需求拆分基于 [`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) 中的待修复问题：

| 审计章节 | 问题描述 | 对应需求 |
|---------|---------|---------|
| §4.1 | SessionMonitor 核心方法未被 CLI 调用 | REQ-001 |
| §4.2 | RetryDispatcher 核心方法未被调用 | REQ-002 |
| §4.3 | workflow.py 新增方法未被调用 | REQ-003 |
| §4.4 | workflow_state.json 新增字段无写入 | REQ-004 |
| §7 P2 | 文档与代码一致性 | REQ-005 |

**已修复问题**（不在需求范围内）：
- §3.1 `artifacts` 字段与物理路径双重失效 ✅
- §3.2 `discovery` 阶段路径配置错误 ✅

---

## 6. 测试策略

### 6.1 单元测试

每个需求都包含独立的单元测试，测试范围：
- 正常流程：所有方法的正常调用
- 边界情况：空值、极限值、异常输入
- 异常情况：错误处理、异常恢复

### 6.2 集成测试

需求之间的集成点需要额外测试：
- REQ-001 + REQ-002：session 失败后的重派流程
- REQ-001 + REQ-003：session 完成后的阶段推进
- REQ-003 + REQ-004：阶段推进时的字段写入

### 6.3 端到端测试

完整的 PM 工作流测试：
1. 派发子任务 → 注册 session
2. 子任务执行 → 更新 session 状态
3. 子任务完成 → 标记完成
4. 审核通过 → 推进阶段
5. 阶段推进 → 写入 workflow_state
6. PM 中断 → 恢复状态

### 6.4 集成测试场景（跨 REQ）

以下集成测试场景覆盖多个 REQ 的交互：

#### IT-001: Session 失败 → 自动重派全流程

**覆盖**：REQ-001 + REQ-002

**场景**：
1. 注册 session（REQ-001 `session-register`）
2. 标记 session 失败（REQ-001 `session-fail`）
3. 分类失败原因（REQ-002 `retry-classify`）
4. 决定重试（REQ-002 `retry-decide`）
5. 准备重派（REQ-002 `retry-prepare`）
6. 验证新 session 已注册

**验收**：重派的新 session 状态为 PENDING，与原 session 的链接关系正确。

---

#### IT-002: Session 完成 → 阶段推进 → 状态写入

**覆盖**：REQ-001 + REQ-003 + REQ-004

**场景**：
1. 注册 session（REQ-001 `session-register`）
2. 标记 session 完成（REQ-001 `session-complete`）
3. 推进阶段（REQ-003 `phase-advance`）
4. 验证 `workflow_state.json` 字段更新（REQ-004）

**验收**：`current_phase`、`current_session_id`、`checkpoints` 三个字段均正确写入。

---

#### IT-003: Approve 通过 → 自动阶段推进

**覆盖**：REQ-003 + REQ-004

**场景**：
1. 执行 `pm approve --phase review`（审核通过）
2. 验证自动调用 `advance_phase()`（REQ-003）
3. 验证 checkpoint 记录（REQ-004）
4. 验证 `current_phase` 更新为 "approve"

**验收**：approve 命令审核通过后，阶段自动推进且 checkpoint 正确记录。

---

#### IT-004: 写入失败恢复后重新推进

**覆盖**：REQ-003 + REQ-004

**场景**：
1. 模拟 `workflow_state.json` 权限不足
2. 执行 `pm phase-advance`（应返回错误码 43）
3. 修复权限
4. 重新执行 `pm phase-advance`（应成功）
5. 验证 checkpoint 和字段正确

**验收**：恢复后重新推进，数据一致无重复 checkpoint。

---

#### IT-005: STUCK session 人工干预全流程

**覆盖**：REQ-001 + REQ-002

**场景**：
1. 注册 session → 检测 STUCK（REQ-001）
2. 人工标记失败（`session-fail`）
3. 分类并重试（REQ-002）
4. 新 session 恢复正常

**验收**：STUCK → FAILED → retry 的完整链路。

---

### 6.5 性能基线

**测试环境**：
| 项目 | 规格 |
|------|------|
| CPU | 2 核（云服务器标准规格） |
| 内存 | 4 GB |
| 磁盘 | SSD，至少 10 GB 可用空间 |
| 操作系统 | Ubuntu 22.04+ |

**数据规模**：
| 数据项 | 测试规模 | 性能指标 |
|-------|---------|---------|
| Session 数量 | ≤ 100 个 | `pm status` < 2s |
| Checkpoint 数量 | ≤ 100 条 | `pm state-get` < 500ms |
| 单次 CLI 执行 | - | < 500ms |
| 单次字段写入 | - | < 100ms |
| 原子写入（含锁） | - | < 200ms |

> 注：以上为基线指标，实际性能应通过 CI 基准测试监控。超出基线时应调查原因。

---

### 6.6 实现路径说明

本文档中所有 CLI 命令（如 `pm session-register`、`pm phase-advance` 等）为**主要实现路径**。同时也支持：

> **或经批准的等效自动化调用（须可审计）**

具体含义：
- 通过 OpenClaw 的 `sessions_spawn` 等平台层能力间接触发时，必须确保调用可被审计（有日志记录）
- 自动化调用须经过 Code Review 批准
- 审计要求：每次调用须记录调用者、参数、时间戳、结果

---

## 7. 验收标准

所有需求完成后，系统应满足：

1. **Session 追踪完整**：所有子任务状态可追踪
2. **失败可恢复**：失败任务可自动重试或人工介入
3. **状态可恢复**：PM 中断后可恢复到之前状态
4. **文档与代码一致**：SKILL.md 准确反映实际实现

---

_版本: v1.0 | 日期: 2026-03-23_
