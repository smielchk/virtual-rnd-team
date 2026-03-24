# REQ-003: advance_phase() 工作流集成

> 需求编号：REQ-003 | 优先级：P1 | 状态：待开发
> 
> **边界说明**：REQ-003 聚焦于 **CLI 入口、approve 集成、调用现有方法**。`advance_phase()` 内部的字段写入逻辑（原子写入、并发安全、数据迁移）由 REQ-004 负责。REQ-003 只关心「调用 `advance_phase()` 并获取结果」，不关心其内部如何写入文件。

---

## 1. 问题描述

### 1.1 问题来源

引用审计文档：[`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) §4.3

### 1.2 问题现象

Step 6 新增的 `WorkflowManager` 方法没有被任何 CLI 命令调用，导致：

- PM 中断后无法恢复状态
- 阶段流转不记录 checkpoint
- 状态恢复机制失效

### 1.3 未调用的方法

| 方法 | 用途 | CLI 入口 | 实际调用 |
|-----|------|---------|---------|
| `get_current_state()` | 获取当前状态 | ❌ 无 | ❌ 无 |
| `recover_state()` | 状态恢复策略 | ❌ 无 | ❌ 无 |
| `advance_phase()` | 推进阶段 + checkpoint | ❌ 无 | ❌ 无 |

### 1.4 代码位置

- 定义：`src/core/workflow.py:428-598`
- 调用点：无

---

## 2. 验收标准

### 2.1 功能验收

- [ ] **AC-001**: PM 可通过 `phase-advance` CLI 命令推进阶段
- [ ] **AC-002**: PM 可通过 `state-get` CLI 命令获取当前状态
- [ ] **AC-003**: PM 可通过 `state-recover` CLI 命令恢复状态
- [ ] **AC-004**: `approve` 命令审核通过后自动调用 `advance_phase()`
- [ ] **AC-005**: 阶段推进自动记录 checkpoint

### 2.2 数据验收

- [ ] **AC-006**: `workflow_state.json` 的 `current_phase` 字段正确更新
- [ ] **AC-007**: `workflow_state.json` 的 `current_session_id` 字段正确更新
- [ ] **AC-008**: `workflow_state.json` 的 `checkpoints` 字段正确记录

### 2.3 集成验收

- [ ] **AC-009**: 阶段推进与 session 生命周期正确关联
- [ ] **AC-010**: 状态恢复能够正确识别当前阶段
- [ ] **AC-011**: checkpoint 记录包含完整的上下文信息

### 2.4 异常验收

- [ ] **AC-012**: 非法阶段转换被阻止
- [ ] **AC-013**: 状态恢复失败有明确的错误处理
- [ ] **AC-014**: checkpoint 记录失败不影响主流程

---

## 3. 测试用例设计

### 3.1 正常流程测试

#### TC-001: 手动推进阶段（基本流程）

**前置条件**：
- workflow 已初始化
- 当前阶段为 "discovery"

**测试步骤**：
```bash
pm phase-advance \
  --phase "architect" \
  --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回成功
- 输出包含阶段推进信息：
  ```json
  {
    "previous_phase": "discovery",
    "new_phase": "architect",
    "advanced_at": 1711234567.123,
    "checkpoint_id": "cp_20260323_123456"
  }
  ```
- `workflow_state.json` 更新：
  ```json
  {
    "current_phase": "architect",
    "current_session_id": "agent:pm:main",
    "checkpoints": [
      {
        "checkpoint_id": "cp_20260323_123456",
        "phase": "architect",
        "timestamp": 1711234567.123,
        "session_id": "agent:pm:main"
      }
    ]
  }
  ```

**验证点**：
- [ ] previous_phase 正确
- [ ] new_phase 正确
- [ ] checkpoint 记录完整
- [ ] 时间戳有效

---

#### TC-002: 获取当前状态

**前置条件**：
- TC-001 已执行
- workflow_state.json 存在

**测试步骤**：
```bash
pm state-get
```

**预期结果**：
- 命令返回成功
- 输出包含当前状态：
  ```json
  {
    "current_phase": "architect",
    "current_session_id": "agent:pm:main",
    "phases": {
      "discovery": {
        "status": "COMPLETED",
        "completed_at": 1711234567.123
      },
      "architect": {
        "status": "IN_PROGRESS",
        "started_at": 1711234567.123
      },
      "code": {
        "status": "PENDING"
      },
      "review": {
        "status": "PENDING"
      },
      "approve": {
        "status": "PENDING"
      },
      "merge": {
        "status": "PENDING"
      }
    },
    "last_checkpoint": {
      "checkpoint_id": "cp_20260323_123456",
      "phase": "architect",
      "timestamp": 1711234567.123
    }
  }
  ```

**验证点**：
- [ ] current_phase 正确
- [ ] 各阶段状态准确
- [ ] checkpoint 信息完整

---

#### TC-003: 状态恢复（有 checkpoint）

**前置条件**：
- 多个阶段已完成，至少有 2 个 checkpoint
- 当前阶段为 "review"

**测试步骤**：
```bash
pm state-recover
```

**预期结果**：
- 命令返回成功
- 输出包含恢复建议：
  ```json
  {
    "recovered_state": {
      "current_phase": "review",
      "current_session_id": "agent:pm:main"
    },
    "recommendations": [
      {
        "action": "resume_review",
        "description": "继续 review 阶段的审核工作",
        "command": "pm approve --phase review"
      }
    ],
    "pending_sessions": [
      {
        "session_id": "agent:reviewer:subagent:123",
        "status": "RUNNING",
        "phase": "review"
      }
    ]
  }
  ```

**验证点**：
- [ ] 恢复状态准确
- [ ] 建议操作明确
- [ ] pending sessions 正确识别

---

#### TC-004: approve 命令自动推进阶段

**前置条件**：
- 当前阶段为 "review"
- review 阶段有产出物
- 所有审核项通过

**测试步骤**：
```bash
pm approve --phase review
```

**预期结果**：
- 命令返回成功
- 输出包含审核结果和阶段推进信息：
  ```json
  {
    "review_result": {
      "passed": true,
      "items_reviewed": 5,
      "items_passed": 5
    },
    "phase_advanced": {
      "from": "review",
      "to": "approve",
      "checkpoint_id": "cp_20260323_234567"
    }
  }
  ```
- `workflow_state.json` 的 `current_phase` 更新为 "approve"
- 新增 checkpoint 记录

**验证点**：
- [ ] 审核通过后自动推进
- [ ] checkpoint 正确记录
- [ ] 不需要手动调用 phase-advance

---

#### TC-005: 多次阶段推进

**前置条件**：
- workflow 初始状态

**测试步骤**：
```bash
pm phase-advance --phase discovery --session-id "agent:pm:main"
pm phase-advance --phase architect --session-id "agent:pm:main"
pm phase-advance --phase code --session-id "agent:pm:main"
pm state-get
```

**预期结果**：
- 每次推进都成功
- `checkpoints` 数组包含 3 条记录
- `current_phase` 为 "code"
- 各阶段状态正确

**验证点**：
- [ ] 连续推进正确
- [ ] checkpoint 历史完整
- [ ] 状态一致性

---

#### TC-006: checkpoint 包含上下文信息

**前置条件**：
- 当前阶段为 "code"
- 有活跃的 sessions

**测试步骤**：
```bash
pm phase-advance \
  --phase "review" \
  --session-id "agent:pm:main" \
  --context '{"pr_url": "https://github.com/xxx/pr/123"}'
```

**预期结果**：
- checkpoint 记录包含 context：
  ```json
  {
    "checkpoint_id": "cp_20260323_345678",
    "phase": "review",
    "timestamp": 1711234999.123,
    "session_id": "agent:pm:main",
    "context": {
      "pr_url": "https://github.com/xxx/pr/123"
    },
    "active_sessions": [
      "agent:coder:subagent:456"
    ]
  }
  ```

**验证点**：
- [ ] context 字段保存
- [ ] active_sessions 记录
- [ ] 信息完整

---

### 3.2 边界情况测试

#### TC-007: 跳过阶段推进（非法）

**前置条件**：
- 当前阶段为 "discovery"

**测试步骤**：
```bash
pm phase-advance --phase code --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- 错误信息指出不能跳过 "architect" 阶段
- `workflow_state.json` 不被修改

**验证点**：
- [ ] 阶段转换规则强制执行
- [ ] 错误信息明确
- [ ] 数据不被破坏

---

#### TC-008: 回退阶段（非法）

**前置条件**：
- 当前阶段为 "review"

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- 错误信息指出不能回退到已完成阶段
- 建议使用状态恢复命令

**验证点**：
- [ ] 不允许随意回退
- [ ] 提供替代方案

---

#### TC-009: 推进到最后一个阶段后再推进

**前置条件**：
- 当前阶段为 "merge"（最后一个阶段）

**测试步骤**：
```bash
pm phase-advance --phase done --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回成功（或根据设计返回警告）
- 标记工作流完成
- checkpoint 记录最终状态

**验证点**：
- [ ] 处理最后一个阶段的边界
- [ ] 工作流完成标记

---

#### TC-010: 状态恢复无 checkpoint

**前置条件**：
- workflow_state.json 为空或无 checkpoints

**测试步骤**：
```bash
pm state-recover
```

**预期结果**：
- 命令返回成功
- 输出提示无可用恢复点
- 建议从头开始

**验证点**：
- [ ] 处理无 checkpoint 的情况
- [ ] 提供建议

---

#### TC-011: 恢复损坏的 checkpoint

**前置条件**：
- checkpoints 数组包含无效数据（如缺少必要字段）

**测试步骤**：
```bash
pm state-recover
```

**预期结果**：
- 命令返回警告
- 跳过损坏的 checkpoint
- 使用有效的 checkpoint 恢复

**验证点**：
- [ ] 容错处理
- [ ] 不崩溃

---

#### TC-012: 并发阶段推进

**前置条件**：
- 使用并发测试工具

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main" &
pm phase-advance --phase architect --session-id "agent:pm:main" &
wait
```

**预期结果**：
- 仅一个命令成功
- 另一个返回 "阶段已变更" 错误
- checkpoint 记录一致

**验证点**：
- [ ] 并发控制正确
- [ ] 无重复 checkpoint

---

#### TC-013: 指定不存在的阶段

**测试步骤**：
```bash
pm phase-advance --phase "nonexistent" --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- 列出所有有效阶段

**验证点**：
- [ ] 阶段验证正确
- [ ] 错误信息有用

---

### 3.3 异常情况测试

#### TC-014: workflow_state.json 不存在

**前置条件**：
- workflow_state.json 不存在

**测试步骤**：
```bash
pm phase-advance --phase discovery --session-id "agent:pm:main"
```

**预期结果**：
- 命令自动创建新文件
- 初始化为 discovery 阶段
- checkpoint 记录正确

**验证点**：
- [ ] 自动创建
- [ ] 数据完整

---

#### TC-015: workflow_state.json 损坏

**前置条件**：
- workflow_state.json 包含无效 JSON

**测试步骤**：
```bash
pm state-get
```

**预期结果**：
- 命令返回错误
- 错误信息指出 JSON 解析失败
- 建议修复或重新初始化

**验证点**：
- [ ] 错误处理优雅
- [ ] 提供有用建议

---

#### TC-016: checkpoint 写入失败

**前置条件**：
- 模拟文件写入失败（权限、空间等）

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回警告（非错误）
- 阶段推进仍然成功
- 提示 checkpoint 记录失败

**验证点**：
- [ ] checkpoint 失败不阻断主流程
- [ ] 明确提示

---

#### TC-017: advance_phase() 方法内部错误

**前置条件**：
- 模拟 advance_phase() 抛出异常

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- workflow_state 不被破坏
- 错误信息明确

**验证点**：
- [ ] 异常处理正确
- [ ] 数据一致性

---

#### TC-018: approve 审核失败不推进阶段

**前置条件**：
- 当前阶段为 "review"
- 部分审核项不通过

**测试步骤**：
```bash
pm approve --phase review
```

**预期结果**：
- 命令返回失败
- 阶段不推进
- 不记录 checkpoint
- 输出失败原因

**验证点**：
- [ ] 审核失败不推进
- [ ] 状态不变

---

## 4. 实现要点

### 4.1 CLI 命令设计

新增 3 个 CLI 命令：

```python
# main.py 新增命令

# 1. phase-advance - 推进阶段
phase_advance_parser = subparsers.add_parser(
    "phase-advance",
    help="推进到下一阶段"
)
phase_advance_parser.add_argument("--phase", required=True, help="目标阶段")
phase_advance_parser.add_argument("--session-id", default="agent:pm:main", help="当前 session ID")
phase_advance_parser.add_argument("--context", help="JSON 格式的上下文信息")
phase_advance_parser.add_argument("--force", action="store_true", help="强制推进（跳过验证）")
phase_advance_parser.add_argument("--reason", default="", help="强制操作的说明（配合 --force 使用）")

# 2. state-get - 获取当前状态
state_get_parser = subparsers.add_parser(
    "state-get",
    help="获取当前工作流状态"
)
state_get_parser.add_argument("--format", choices=["json", "summary"], default="json")
state_get_parser.add_argument("--include-history", action="store_true", help="包含完整历史")

# 3. state-recover - 状态恢复
state_recover_parser = subparsers.add_parser(
    "state-recover",
    help="恢复工作流状态"
)
state_recover_parser.add_argument("--checkpoint-id", help="指定恢复到某个 checkpoint")
state_recover_parser.add_argument("--dry-run", action="store_true", help="仅显示恢复计划，不执行")
```

### 4.2 approve 命令修改

在 `approve` 命令中集成 `advance_phase()`：

```python
# main.py approve 命令逻辑

def handle_approve(args):
    # 现有逻辑：执行审核
    result = wf.review_engine.run_review(
        phase=args.phase,
        review_paths=review_paths,
        auto=args.auto
    )
    
    # 新增逻辑：审核通过后推进阶段
    if result.all_passed:
        # 写入 approval_history.json（现有逻辑）
        _write_approval_history(args.phase, result)
        
        # 推进阶段（新增）
        # 注意：advance_phase() 内部字段写入由 REQ-004 实现
        advance_result = wf.advance_phase(
            new_phase=_get_next_phase(args.phase),
            session_id=current_session_id,
            context={
                "approval_result": result.to_dict(),
                "reviewed_at": time.time()
            }
        )
        
        # 输出推进信息
        print(f"✓ 阶段已推进: {args.phase} → {advance_result['new_phase']}")
        print(f"  Checkpoint ID: {advance_result['checkpoint_id']}")
```

### 4.3 阶段定义和转换规则

```python
# config/phases.yaml 或代码中定义

PHASES = [
    "discovery",   # 需求发现
    "requirement", # 需求分析（与 SKILL.md 真实阶段名一致）
    "architect",   # 架构设计
    "code",        # 代码实现
    "review",      # 代码审核
    "approve",     # 审批确认
    "merge"        # 合并部署
]

PHASE_TRANSITIONS = {
    "discovery": ["requirement"],
    "requirement": ["architect"],
    "architect": ["code"],
    "code": ["review"],
    "review": ["approve"],
    "approve": ["merge"],
    "merge": []  # 最终阶段
}
```

### 4.3.1 阶段异常规则

| 场景 | 默认行为 | `--force` 行为 |
|------|---------|---------------|
| **阶段失败后回退** | ❌ 不允许回退到已完成阶段 | ✅ `--force` 允许回退，记录原因到 checkpoint context |
| **跳过阶段** | ❌ 不允许跳过中间阶段 | ✅ `--force` 允许跳过，跳过的阶段标记为 `SKIPPED` |
| **失败阶段重新推进** | ❌ 失败的阶段不可直接推进到下一阶段，须先修复或重试 | ✅ `--force` 强制推进，记录警告到 checkpoint |

**回退示例**：
```bash
# 回退到 architect 阶段（默认被阻止）
pm phase-advance --phase architect --session-id "agent:pm:main"
# 错误：不允许回退到已完成阶段 architect

# 强制回退
pm phase-advance --phase architect --session-id "agent:pm:main" --force --reason "架构需要重新设计"
# 成功：architect 阶段状态重置为 IN_PROGRESS，记录 checkpoint 含 force_reason
```

**跳过示例**：
```bash
# 跳过 requirement 阶段（默认被阻止）
pm phase-advance --phase architect --session-id "agent:pm:main"
# 错误：当前阶段为 discovery，不能跳过 requirement

# 强制跳过
pm phase-advance --phase architect --session-id "agent:pm:main" --force --reason "需求已由上游提供"
# 成功：requirement 标记为 SKIPPED，推进到 architect
```

> 注：`--force` 操作均需记录到 checkpoint 的 `context.force_reason` 字段，并在审批日志中标记为「强制操作」。

### 4.4 数据结构与 Checkpoint 格式

`advance_phase()` 的数据结构设计、checkpoint 格式、原子写入策略由 **REQ-004 §4.1~§4.5** 负责。REQ-003 的 CLI 命令只需调用 `wf.advance_phase()` 并消费其返回值。

关于 checkpoint 的写入时机：
- `advance_phase()` 被调用时，**在所有字段验证通过后、写入 workflow_state.json 之前**创建 checkpoint 对象
- checkpoint 随同 `current_phase`、`current_session_id` 等字段一起原子写入
- 若写入失败，checkpoint 不生效（REQ-004 负责恢复逻辑）

### 4.5 状态恢复策略

```python
def recover_state():
    """状态恢复策略"""
    state = load_workflow_state()
    
    # 1. 检查当前阶段
    current_phase = state.get("current_phase")
    current_session_id = state.get("current_session_id")
    
    # 2. 检查活跃的 sessions
    active_sessions = _get_active_sessions(state)
    
    # 3. 检查最近的 checkpoint
    last_checkpoint = state.get("checkpoints", [])[-1] if state.get("checkpoints") else None
    
    # 4. 生成恢复建议
    recommendations = _generate_recommendations(current_phase, active_sessions)
    
    return {
        "recovered_state": {
            "current_phase": current_phase,
            "current_session_id": current_session_id
        },
        "last_checkpoint": last_checkpoint,
        "active_sessions": active_sessions,
        "recommendations": recommendations
    }
```

### 4.6 集成点

与现有功能的集成：

1. **与 approve 命令集成**：审核通过后自动推进阶段
2. **与 session monitor 集成**：checkpoint 记录活跃 sessions
3. **与 retry dispatcher 集成**：状态恢复时识别失败的 sessions

---

## 5. 依赖关系

### 5.1 前置依赖

- **REQ-001**: SessionMonitor CLI 集成
  - checkpoint 需要记录活跃的 sessions
  - 状态恢复需要查询 session 状态

### 5.2 后置依赖

以下需求依赖本需求：
- **REQ-004**: workflow_state 新字段写入完善（需要 advance_phase 被调用）
- **REQ-005**: 文档与代码一致性（需要实现完成后更新文档）

---

## 6. 风险评估

### 6.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 阶段转换规则过于严格 | 中 | 中 | 提供 force 选项、允许配置覆盖 |
| checkpoint 记录过多影响性能 | 低 | 低 | 限制历史记录数量、定期清理 |
| 状态恢复逻辑复杂 | 中 | 中 | 充分测试、提供 dry-run 选项 |
| approve 集成影响现有流程 | 低 | 高 | 渐进式集成、保持向后兼容 |

### 6.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 用户不理解阶段推进机制 | 中 | 低 | 完善文档、提供可视化 |
| 阶段推进时机错误 | 低 | 高 | 明确触发条件、提供撤销机制 |

### 6.3 实施风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 与现有 approve 命令冲突 | 低 | 高 | Code Review、充分集成测试 |
| 数据迁移问题 | 中 | 中 | 提供迁移脚本、向后兼容 |

---

## 7. 验收检查清单

### 7.1 功能验收

- [ ] 所有 3 个新 CLI 命令可正常执行
- [ ] `approve` 命令自动推进阶段
- [ ] checkpoint 记录完整
- [ ] 状态恢复正确

### 7.2 测试验收

- [ ] 所有正常流程测试（TC-001 ~ TC-006）通过
- [ ] 所有边界情况测试（TC-007 ~ TC-013）通过
- [ ] 所有异常情况测试（TC-014 ~ TC-018）通过
- [ ] 单元测试覆盖率 ≥ 80%
- [ ] 与 REQ-001 的集成测试通过

### 7.3 文档验收

- [ ] CLI 命令帮助信息完整
- [ ] 阶段转换规则文档完整
- [ ] 状态恢复指南

### 7.4 性能验收

- [ ] 阶段推进命令执行时间 < 300ms
- [ ] 状态获取命令执行时间 < 200ms
- [ ] 状态恢复命令执行时间 < 500ms

---

## 8. 交付物

1. **代码**：
   - `src/main.py`（新增 3 个 CLI 命令，修改 approve 命令）
   - `src/core/workflow.py`（如有修改）

2. **测试**：
   - `tests/test_phase_workflow.py`（单元测试）
   - `tests/integration/test_approve_integration.py`（集成测试）

3. **文档**：
   - CLI 命令帮助信息
   - 阶段转换规则说明
   - 状态恢复指南

4. **配置**：
   - `config/phases.yaml`（阶段定义配置，如需外部化）

---

_需求编号: REQ-003 | 版本: v1.0 | 日期: 2026-03-23_
