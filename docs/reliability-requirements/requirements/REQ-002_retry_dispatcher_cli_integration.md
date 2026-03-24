# REQ-002: RetryDispatcher CLI 集成

> 需求编号：REQ-002 | 优先级：P0 | 状态：待开发

---

## 0. 术语约定

> **重要说明**：本文档中所有涉及 session 注册/派发的命令名统一使用 `session-register`（与 REQ-001 一致）。
> 
> - `session-register`：本系统（PM CLI）的命令，用于向 `session_registry.json` 注册子任务
> - `sessions_spawn`：OpenClaw 平台层的命令，用于实际创建子代理进程
> - **关系**：`retry-prepare --auto-dispatch` 时内部会调用 `sessions_spawn`；手动场景下 PM 先调 `session-register` 再由 OpenClaw 层 spawn。两者是不同层的职责，不应混用。
> 
> 文档中出现 `sessions_spawn` 时，均指 OpenClaw 平台层能力，非 PM CLI 命令。

---

## 1. 问题描述

### 1.1 问题来源

引用审计文档：[`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) §4.2

### 1.2 问题现象

`RetryDispatcher` 已在 `WorkflowManager` 中初始化，但核心方法没有 CLI 入口，导致：

- 失败重派机制完全失效
- 无法自动重试失败任务
- 无法生成人工介入通知

### 1.3 SKILL.md 协议要求 vs 实际情况

| 方法 | SKILL.md 要求 | CLI 入口 | 实际调用 |
|-----|--------------|---------|---------|
| `classify_failure()` | 失败分类 | ❌ 无 | ❌ 无 |
| `should_retry()` | 重试决策 | ❌ 无 | ⚠️ `recover_state()` 内部 |
| `prepare_retry()` | 重派执行 | ❌ 无 | ❌ 无 |
| `build_human_notification()` | 人工介入 | ❌ 无 | ❌ 无 |

### 1.4 代码位置

- 定义：`src/core/retry_dispatcher.py:85-345`
- 初始化：`src/core/workflow.py:57`
- 调用点：仅 `recover_state()` 内部（约 `workflow.py:524`；`recover_state()` 无 CLI 入口，整条链路未激活）

---

## 2. 验收标准

### 2.1 功能验收

- [ ] **AC-001**: PM 可通过 `retry-classify` CLI 命令对失败进行分类
- [ ] **AC-002**: PM 可通过 `retry-decide` CLI 命令判断是否可重试
- [ ] **AC-003**: PM 可通过 `retry-prepare` CLI 命令准备重派任务
- [ ] **AC-004**: PM 可通过 `retry-notify` CLI 命令生成人工介入通知
- [ ] **AC-005**: 重试次数限制机制正常工作
- [ ] **AC-006**: 指数退避机制正常工作

### 2.2 数据验收

- [ ] **AC-007**: 失败分类结果写入 session 记录
- [ ] **AC-008**: 重试历史正确记录（次数、时间、原因）
- [ ] **AC-009**: 人工通知格式符合 SKILL.md 规范

### 2.3 异常验收

- [ ] **AC-010**: 达到最大重试次数后明确提示
- [ ] **AC-011**: 不支持重试的失败类型明确提示
- [ ] **AC-012**: 重派失败有明确的错误处理

---

## 3. 测试用例设计

### 3.1 正常流程测试

#### TC-001: 失败分类（可重试类型）

**前置条件**：
- session 存在，状态为 FAILED
- error_type 为可重试类型（如 "TIMEOUT", "RESOURCE_UNAVAILABLE"）

**测试步骤**：
```bash
pm retry-classify \
  --session-id "agent:architect:subagent:12345"
```

**预期结果**：
- 命令返回成功
- 输出包含失败分类信息：
  ```json
  {
    "session_id": "agent:architect:subagent:12345",
    "error_type": "TIMEOUT",
    "category": "TRANSIENT",
    "retryable": true,
    "suggested_action": "retry_with_backoff"
  }
  ```
- session 记录中保存分类结果

**验证点**：
- [ ] error_type 正确识别
- [ ] category 分类准确
- [ ] retryable 判断正确
- [ ] suggested_action 合理

---

#### TC-002: 失败分类（不可重试类型）

**前置条件**：
- session 状态为 FAILED
- error_type 为不可重试类型（如 "VALIDATION_ERROR", "LOGIC_ERROR"）

**测试步骤**：
```bash
pm retry-classify \
  --session-id "agent:architect:subagent:67890"
```

**预期结果**：
- 命令返回成功
- 输出包含失败分类信息：
  ```json
  {
    "session_id": "agent:architect:subagent:67890",
    "error_type": "VALIDATION_ERROR",
    "category": "PERMANENT",
    "retryable": false,
    "suggested_action": "human_intervention"
  }
  ```

**验证点**：
- [ ] 不可重试类型正确识别
- [ ] suggested_action 为 "human_intervention"

---

#### TC-003: 重试决策（第一次重试）

**前置条件**：
- TC-001 已执行
- session 当前重试次数为 0

**测试步骤**：
```bash
pm retry-decide \
  --session-id "agent:architect:subagent:12345"
```

**预期结果**：
- 命令返回成功
- 输出包含重试决策：
  ```json
  {
    "session_id": "agent:architect:subagent:12345",
    "should_retry": true,
    "retry_count": 0,
    "max_retries": 3,
    "backoff_seconds": 10,
    "reason": "Transient error, first retry"
  }
  ```

**验证点**：
- [ ] should_retry 为 true
- [ ] backoff_seconds 计算正确（首次）
- [ ] retry_count 准确

---

#### TC-004: 准备重派任务

**前置条件**：
- TC-003 已执行
- should_retry 为 true

**测试步骤**：
```bash
pm retry-prepare \
  --session-id "agent:architect:subagent:12345" \
  --original-task "为 PRD 创建架构设计"
```

**预期结果**：
- 命令返回成功
- 输出包含重派信息：
  ```json
  {
    "session_id": "agent:architect:subagent:12345",
    "original_session_id": "agent:architect:subagent:12345",
    "new_session_id": "agent:architect:subagent:12345:retry:1",
    "retry_count": 1,
    "task": "为 PRD 创建架构设计",
    "backoff_applied": 10,
    "status": "READY_FOR_DISPATCH"
  }
  ```
- 新 session 已注册（状态为 PENDING）
- 重试历史已更新

**验证点**：
- [ ] 新 session_id 生成正确
- [ ] retry_count 增加
- [ ] 原有 session 链接到新 session
- [ ] 重派任务描述正确

---

#### TC-005: 生成人工介入通知

**前置条件**：
- session 状态为 FAILED
- error_type 为不可重试类型

**测试步骤**：
```bash
pm retry-notify \
  --session-id "agent:architect:subagent:67890"
```

**预期结果**：
- 命令返回成功
- 输出包含人工通知（Markdown 格式）：
  ```markdown
  # ⚠️ 任务失败 - 需要人工介入

  **Session ID**: agent:architect:subagent:67890
  **Agent**: architect-agent
  **Phase**: architect
  **任务**: 设计架构文档

  ## 失败详情

  **错误类型**: VALIDATION_ERROR
  **错误信息**: PRD 文件格式不符合规范
  **失败时间**: 2026-03-23 12:34:56

  ## 建议操作

  1. 检查 PRD 文件格式
  2. 修复验证错误
  3. 使用 `pm session-register` 重新派发任务

  ## 命令示例

  ```bash
  pm session-register \
    --session-id "agent:architect:subagent:67890:retry:manual" \
    --agent "architect-agent" \
    --phase "architect" \
    --label "设计架构文档（手动重派）"
  ```
  ```
- 通知已保存到文件（如 `.staging/notifications/session_67890.md`）

**验证点**：
- [ ] 通知格式完整
- [ ] 包含所有必要信息
- [ ] 提供可执行的建议
- [ ] 文件保存正确

---

#### TC-006: 指数退避机制

**前置条件**：
- session 已重试 2 次
- 下一次是第 3 次重试

**测试步骤**：
```bash
pm retry-decide \
  --session-id "agent:architect:subagent:12345"
```

**预期结果**：
- 输出包含正确的退避时间：
  ```json
  {
    "backoff_seconds": 40,  // 10 * 2^2 = 40
    "backoff_formula": "10 * 2^(retry_count)"
  }
  ```

**验证点**：
- [ ] 退避时间按指数增长
- [ ] 符合公式 `base * 2^retry_count`
- [ ] 达到最大值后不再增长

---

#### TC-007: 达到最大重试次数

**前置条件**：
- session 已重试 3 次（达到 max_retries）
- session 仍然失败

**测试步骤**：
```bash
pm retry-decide \
  --session-id "agent:architect:subagent:12345"
```

**预期结果**：
- 输出包含决策：
  ```json
  {
    "should_retry": false,
    "reason": "Max retries (3) exceeded",
    "retry_count": 3,
    "max_retries": 3,
    "suggested_action": "human_intervention"
  }
  ```

**验证点**：
- [ ] should_retry 为 false
- [ ] 原因明确
- [ ] 建议人工介入

---

### 3.2 边界情况测试

#### TC-008: 分类不存在的 session

**前置条件**：
- session_id 不存在

**测试步骤**：
```bash
pm retry-classify \
  --session-id "agent:nonexistent:123"
```

**预期结果**：
- 命令返回错误
- 错误信息明确指出 session 不存在

**验证点**：
- [ ] 返回明确的错误码
- [ ] 错误信息准确

---

#### TC-009: 分类非 FAILED 状态的 session

**前置条件**：
- session 状态为 RUNNING

**测试步骤**：
```bash
pm retry-classify \
  --session-id "agent:running:123"
```

**预期结果**：
- 命令返回错误或警告
- 提示只能对 FAILED 状态的 session 进行分类

**验证点**：
- [ ] 状态验证正确
- [ ] 错误/警告信息明确

---

#### TC-010: 重试决策时无失败信息

**前置条件**：
- session 状态为 FAILED
- error_type 和 error 字段为空

**测试步骤**：
```bash
pm retry-decide \
  --session-id "agent:failed:no-info"
```

**预期结果**：
- 命令返回错误或使用默认值
- 提示失败信息不完整

**验证点**：
- [ ] 处理缺失信息的情况
- [ ] 提供有用的反馈

---

#### TC-011: 未知的 error_type

**前置条件**：
- session 状态为 FAILED
- error_type 为未知类型（如 "UNKNOWN_CUSTOM_ERROR"）

**测试步骤**：
```bash
pm retry-classify \
  --session-id "agent:unknown:error"
```

**预期结果**：
- 命令返回成功
- 使用默认分类策略（如保守地设为不可重试）

**验证点**：
- [ ] 不会崩溃
- [ ] 分类策略合理

---

#### TC-012: 同时重派多个 session

**前置条件**：
- 3 个 session 都可重试

**测试步骤**：
```bash
pm retry-prepare --session-id "agent:1" --session-id "agent:2" --session-id "agent:3"
```

**预期结果**：
- 3 个重派任务都准备成功
- 每个都有独立的新 session_id
- 重试历史分别记录

**验证点**：
- [ ] 批量处理正确
- [ ] 数据隔离

---

#### TC-013: 人工通知文件路径冲突

**前置条件**：
- 通知文件已存在

**测试步骤**：
```bash
pm retry-notify --session-id "agent:test:123"
# 再次执行
pm retry-notify --session-id "agent:test:123"
```

**预期结果**：
- 第二次执行覆盖或追加（根据设计）
- 文件名添加时间戳避免冲突

**验证点**：
- [ ] 不会丢失信息
- [ ] 文件管理策略明确

---

### 3.3 异常情况测试

#### TC-014: RetryDispatcher 实例未初始化

**前置条件**：
- WorkflowManager 未初始化 RetryDispatcher

**测试步骤**：
```bash
pm retry-classify --session-id "agent:test:123"
```

**预期结果**：
- 命令返回错误
- 错误信息指出 RetryDispatcher 未初始化

**验证点**：
- [ ] 优雅处理依赖缺失

---

#### TC-015: sessions_spawn 命令不可用

**前置条件**：
- retry-prepare 需要 sessions_spawn，但该命令不可用

**测试步骤**：
```bash
pm retry-prepare --session-id "agent:test:123" --original-task "test"
```

**预期结果**：
- 命令返回错误或返回准备好的任务信息但不执行派发
- 提示需要手动派发

**验证点**：
- [ ] 处理依赖命令缺失的情况
- [ ] 提供替代方案

---

#### TC-016: 通知文件写入失败

**前置条件**：
- 模拟磁盘权限错误或空间不足

**测试步骤**：
```bash
pm retry-notify --session-id "agent:test:123"
```

**预期结果**：
- 命令返回错误
- 通知内容仍输出到控制台
- 提示文件写入失败

**验证点**：
- [ ] 优雅处理 I/O 错误
- [ ] 通知内容不丢失

---

#### TC-017: 重试历史数据损坏

**前置条件**：
- workflow_state.json 中 retry_history 字段包含无效数据

**测试步骤**：
```bash
pm retry-decide --session-id "agent:test:123"
```

**预期结果**：
- 命令返回错误或使用默认值
- 不会导致系统崩溃

**验证点**：
- [ ] 处理数据损坏
- [ ] 提供恢复建议

---

#### TC-018: 并发重试准备（同一 session）

**前置条件**：
- 使用并发测试工具

**测试步骤**：
```bash
pm retry-prepare --session-id "agent:concurrent:1" ... &
pm retry-prepare --session-id "agent:concurrent:1" ... &
wait
```

**预期结果**：
- 仅一个命令成功
- 另一个返回错误（如 "session already being retried"）
- 重试历史一致

**验证点**：
- [ ] 正确处理并发冲突
- [ ] 无数据损坏

---

## 4. 实现要点

### 4.1 CLI 命令设计

新增 4 个 CLI 命令：

```python
# main.py 新增命令

# 1. retry-classify - 失败分类
retry_classify_parser = subparsers.add_parser(
    "retry-classify",
    help="对失败任务进行分类"
)
retry_classify_parser.add_argument("--session-id", required=True, help="失败的 session ID")

# 2. retry-decide - 重试决策
retry_decide_parser = subparsers.add_parser(
    "retry-decide",
    help="判断是否应该重试失败任务"
)
retry_decide_parser.add_argument("--session-id", required=True)
retry_decide_parser.add_argument("--max-retries", type=int, default=3, help="最大重试次数")
retry_decide_parser.add_argument("--base-backoff", type=int, default=10, help="基础退避秒数")

# 3. retry-prepare - 准备重派
retry_prepare_parser = subparsers.add_parser(
    "retry-prepare",
    help="准备重派失败任务"
)
retry_prepare_parser.add_argument("--session-id", required=True)
retry_prepare_parser.add_argument("--original-task", required=True, help="原始任务描述")
retry_prepare_parser.add_argument("--auto-dispatch", action="store_true", help="自动派发（需 sessions_spawn 可用）")

# 4. retry-notify - 生成人工通知
retry_notify_parser = subparsers.add_parser(
    "retry-notify",
    help="生成人工介入通知"
)
retry_notify_parser.add_argument("--session-id", required=True)
retry_notify_parser.add_argument("--output-dir", default=".staging/notifications", help="通知输出目录")
retry_notify_parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
```

### 4.2 失败分类策略

定义错误类型到分类的映射：

```python
ERROR_CLASSIFICATION = {
    # 可重试的临时错误
    "TRANSIENT": {
        "TIMEOUT": {"retryable": True, "backoff_multiplier": 1.0},
        "RESOURCE_UNAVAILABLE": {"retryable": True, "backoff_multiplier": 1.5},
        "RATE_LIMIT": {"retryable": True, "backoff_multiplier": 2.0},
        "NETWORK_ERROR": {"retryable": True, "backoff_multiplier": 1.0},
    },
    # 不可重试的永久错误
    "PERMANENT": {
        "VALIDATION_ERROR": {"retryable": False, "action": "human_intervention"},
        "LOGIC_ERROR": {"retryable": False, "action": "human_intervention"},
        "PERMISSION_DENIED": {"retryable": False, "action": "check_permissions"},
        "NOT_FOUND": {"retryable": False, "action": "check_resources"},
    },
    # 需要特殊处理
    "SPECIAL": {
        "QUOTA_EXCEEDED": {"retryable": True, "backoff_multiplier": 3.0, "max_wait": 3600},
        "DEPENDENCY_FAILED": {"retryable": "conditional", "check": "dependency_status"},
    }
}
```

### 4.3 指数退避算法

```python
def calculate_backoff(retry_count, base_backoff=10, max_backoff=300):
    """
    计算指数退避时间
    
    公式: min(base * 2^retry_count, max_backoff)
    
    示例:
    - retry_count=0: 10 秒
    - retry_count=1: 20 秒
    - retry_count=2: 40 秒
    - retry_count=3: 80 秒
    - retry_count=4: 160 秒
    - retry_count=5: 300 秒（达到上限）
    """
    backoff = base_backoff * (2 ** retry_count)
    return min(backoff, max_backoff)
```

### 4.4 数据结构

`workflow_state.json` 扩展字段：

```json
{
  "sessions": {
    "agent:architect:subagent:12345": {
      "session_id": "agent:architect:subagent:12345",
      "status": "FAILED",
      "error": "API 请求超时",
      "error_type": "TIMEOUT",
      "failed_at": 1711234567.123,
      "retry_info": {
        "classification": {
          "category": "TRANSIENT",
          "retryable": true,
          "classified_at": 1711234600.456
        },
        "retry_count": 1,
        "retry_history": [
          {
            "attempt": 1,
            "new_session_id": "agent:architect:subagent:12345:retry:1",
            "dispatched_at": 1711234700.789,
            "backoff_seconds": 10,
            "result": "FAILED"
          }
        ],
        "max_retries": 3,
        "last_retry_at": 1711234700.789
      }
    }
  }
}
```

### 4.5 重派流程

```
FAILED Session
      ↓
retry-classify
      ↓
┌─────────────┐
│ retryable?  │
└─────┬───┬───┘
      │   │
  Yes │   │ No
      ↓   ↓
retry-decide  retry-notify
      ↓            ↓
retry-prepare  Human Notification
      ↓
sessions_spawn (if auto-dispatch)
      ↓
New Session (PENDING)
```

### 4.6 人工通知模板

```markdown
# ⚠️ 任务失败 - 需要人工介入

**Session ID**: {session_id}
**Agent**: {agent}
**Phase**: {phase}
**任务**: {label}

## 失败详情

**错误类型**: {error_type}
**错误信息**: {error}
**失败时间**: {failed_at}
**重试次数**: {retry_count}/{max_retries}

## 建议操作

{suggested_actions}

## 重派命令

```bash
pm session-register \
  --session-id "{session_id}:retry:manual" \
  --agent "{agent}" \
  --phase "{phase}" \
  --label "{label}（手动重派）" \
  --summary "{summary}"
```

---
*生成时间: {timestamp}*
```

---

## 5. 依赖关系

### 5.1 前置依赖

- **REQ-001**: SessionMonitor CLI 集成
  - 需要能够查询和更新 session 状态
  - 需要能够注册新的 session（重派时）

### 5.2 后置依赖

以下需求依赖本需求：
- **REQ-003**: advance_phase() 工作流集成（可选，阶段推进可能触发重试）

---

## 6. 风险评估

### 6.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 重试导致资源耗尽 | 中 | 高 | 实施重试次数限制、资源配额 |
| 退避时间过长影响响应速度 | 中 | 中 | 设置最大退避时间、允许手动干预 |
| 分类策略不准确 | 中 | 中 | 提供手动覆盖选项、收集反馈优化 |
| 重派逻辑进入死循环 | 低 | 高 | 硬编码最大重试次数、异常检测 |

### 6.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 人工通知过多导致噪音 | 中 | 中 | 通知聚合、优先级分类 |
| 重派任务与原任务冲突 | 低 | 高 | 检测冲突、提供合并选项 |

### 6.3 实施风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 分类规则不完整 | 高 | 中 | 提供默认策略、允许自定义扩展 |
| 与 sessions_spawn 集成复杂 | 中 | 中 | 提供手动派发选项、文档清晰 |

---

## 7. 验收检查清单

### 7.1 功能验收

- [ ] 所有 4 个 CLI 命令可正常执行
- [ ] 失败分类准确（覆盖所有错误类型）
- [ ] 重试决策正确（考虑次数、退避、分类）
- [ ] 重派准备生成有效的 session
- [ ] 人工通知格式完整、信息准确

### 7.2 测试验收

- [ ] 所有正常流程测试（TC-001 ~ TC-007）通过
- [ ] 所有边界情况测试（TC-008 ~ TC-013）通过
- [ ] 所有异常情况测试（TC-014 ~ TC-018）通过
- [ ] 单元测试覆盖率 ≥ 80%
- [ ] 与 REQ-001 的集成测试通过

### 7.3 文档验收

- [ ] CLI 命令帮助信息完整
- [ ] 错误类型分类文档完整
- [ ] 重试策略说明文档

### 7.4 性能验收

- [ ] 单次分类/决策命令执行时间 < 200ms
- [ ] 通知生成时间 < 500ms

---

## 8. 交付物

1. **代码**：
   - `src/main.py`（新增 4 个 CLI 命令）
   - `src/core/retry_dispatcher.py`（如有修改）

2. **测试**：
   - `tests/test_retry_dispatcher_cli.py`（单元测试）
   - `tests/integration/test_retry_workflow.py`（集成测试）

3. **文档**：
   - CLI 命令帮助信息
   - 错误类型分类表
   - 重试策略说明

4. **配置**：
   - `config/retry_classification.yaml`（错误类型分类配置）

---

_需求编号: REQ-002 | 版本: v1.0 | 日期: 2026-03-23_
