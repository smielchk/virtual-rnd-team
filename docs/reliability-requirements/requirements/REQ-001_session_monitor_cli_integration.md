# REQ-001: SessionMonitor CLI 集成

> 需求编号：REQ-001 | 优先级：P0 | 状态：待开发

---

## 1. 问题描述

### 1.1 问题来源

引用审计文档：[`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) §4.1

### 1.2 问题现象

`SessionMonitor` 已在 `WorkflowManager` 中初始化，但核心方法没有 CLI 入口，导致：

- Session 生命周期管理完全失效
- 无法追踪子任务状态
- STUCK 检测仅被动触发（用户调用 `status` 时）

### 1.3 SKILL.md 协议要求 vs 实际情况

| 方法 | SKILL.md 要求 | CLI 入口 | 实际调用 |
|-----|--------------|---------|---------|
| `register_session()` | PM 派发后**必须**调用 | ❌ 无 | ❌ 无 |
| `poll_and_update()` | PM 收到汇报后**必须**调用 | ❌ 无 | ❌ 无 |
| `mark_completed()` | 子代理完成后**必须**调用 | ❌ 无 | ❌ 无 |
| `mark_failed()` | 检测到失败后**必须**调用 | ❌ 无 | ❌ 无 |
| `detect_stuck_sessions()` | 定期调用 | ❌ 无 | ⚠️ 仅 `get_summary()` 内部 |
| `get_summary()` | `status` 命令 | ✅ 有 | ✅ 有 |

### 1.4 代码位置

- 定义：`src/core/session_monitor.py:174-498`
- 初始化：`src/core/workflow.py:55`
- 调用点：无

---

## 2. 验收标准

### 2.1 功能验收

- [ ] **AC-001**: PM 可通过 `session-register` CLI 命令注册子任务
- [ ] **AC-002**: PM 可通过 `session-poll` CLI 命令更新子任务状态
- [ ] **AC-003**: PM 可通过 `session-complete` CLI 命令标记任务完成
- [ ] **AC-004**: PM 可通过 `session-fail` CLI 命令标记任务失败
- [ ] **AC-005**: `status` 命令输出包含所有注册的 session 状态
- [ ] **AC-006**: STUCK 检测可通过独立 CLI 触发

### 2.2 数据验收

- [ ] **AC-007**: 注册的 session 信息写入 `.staging/session_registry.json`（与 SessionMonitor 数据结构一致）
- [ ] **AC-008**: session 状态变更正确记录时间戳
- [ ] **AC-009**: session 元数据（agent, phase, label, summary）完整保存

### 2.3 异常验收

- [ ] **AC-010**: 重复注册 session_id 返回明确错误
- [ ] **AC-011**: 不存在的 session_id 操作返回明确错误
- [ ] **AC-012**: 无效参数返回明确错误提示

---

## 3. 测试用例设计

### 3.1 正常流程测试

#### TC-001: 注册子任务（基本流程）

**前置条件**：
- workflow 已初始化
- WorkflowManager 实例存在

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:architect:subagent:12345" \
  --agent "architect-agent" \
  --phase "architect" \
  --label "设计架构文档" \
  --summary "为 PRD 创建架构设计"
```

**预期结果**：
- 命令返回成功（exit code 0）
- 输出包含 session_id 和注册时间
- `.staging/session_registry.json` 中新增记录：
  ```json
  {
    "agent:architect:subagent:12345": {
      "session_id": "agent:architect:subagent:12345",
      "agent": "architect-agent",
      "phase": "architect",
      "label": "设计架构文档",
      "summary": "为 PRD 创建架构设计",
      "status": "RUNNING",
      "started_at": 1711234567.123,
      "last_update": 1711234567.123
    }
  }
  ```

**验证点**：
- [ ] session_id 正确保存
- [ ] status 为 "RUNNING"
- [ ] started_at 和 last_update 时间戳有效

---

#### TC-002: 轮询更新子任务状态

**前置条件**：
- TC-001 已执行
- session_id 存在

**测试步骤**：
```bash
# 模拟 PM 收到子代理汇报
pm session-poll \
  --session-id "agent:architect:subagent:12345" \
  --status "RUNNING" \
  --progress "已完成 50%"
```

**预期结果**：
- 命令返回成功
- `.staging/session_registry.json` 中对应 session 的 `last_update` 更新
- 如提供 progress 字段，保存到 session 记录

**验证点**：
- [ ] last_update 时间戳更新
- [ ] progress 字段正确保存（如实现）

---

#### TC-003: 标记任务完成

**前置条件**：
- TC-001 已执行
- session 状态为 RUNNING

**测试步骤**：
```bash
pm session-complete \
  --session-id "agent:architect:subagent:12345" \
  --artifacts "docs/architecture/api_design.md" "docs/architecture/db_schema.md"
```

**预期结果**：
- 命令返回成功
- session 状态变更为 "COMPLETED"
- artifacts 字段包含提供的文件路径
- `completed_at` 时间戳记录

**验证点**：
- [ ] status 为 "COMPLETED"
- [ ] artifacts 数组正确保存
- [ ] completed_at 时间戳有效

---

#### TC-004: 标记任务失败

**前置条件**：
- TC-001 已执行
- session 状态为 RUNNING

**测试步骤**：
```bash
pm session-fail \
  --session-id "agent:architect:subagent:12345" \
  --error "未能找到 PRD 文件" \
  --error-type "RESOURCE_NOT_FOUND"
```

**预期结果**：
- 命令返回成功
- session 状态变更为 "FAILED"
- error 和 error_type 字段保存
- `failed_at` 时间戳记录

**验证点**：
- [ ] status 为 "FAILED"
- [ ] error 信息正确保存
- [ ] failed_at 时间戳有效

---

#### TC-005: 查询 session 状态

**前置条件**：
- 多个 session 已注册（至少 3 个，不同状态）

**测试步骤**：
```bash
pm status
```

**预期结果**：
- 输出包含所有 session 的摘要信息
- 每个 session 显示：session_id, agent, phase, status, 运行时长
- 按状态分组显示（RUNNING, COMPLETED, FAILED, STUCK）

**验证点**：
- [ ] 所有注册的 session 都在输出中
- [ ] 状态分组正确
- [ ] 时间信息准确

---

#### TC-006: 检测 STUCK session

**前置条件**：
- 至少有一个 session 超过超时阈值（如 2 小时未更新）

**测试步骤**：
```bash
pm session-detect-stuck --timeout 7200
```

**预期结果**：
- 输出所有超过 7200 秒未更新的 session
- 这些 session 状态标记为 "STUCK"
- `.staging/session_registry.json` 中状态更新

**验证点**：
- [ ] 正确识别超时 session
- [ ] 状态变更为 STUCK
- [ ] last_update 时间戳正确判断

---

### 3.2 边界情况测试

#### TC-007: 注册已存在的 session_id

**前置条件**：
- session_id "agent:architect:subagent:12345" 已注册

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:architect:subagent:12345" \
  --agent "architect-agent" \
  --phase "architect" \
  --label "重复注册"
```

**预期结果**：
- 命令返回错误（exit code 非 0）
- 错误信息明确指出 session_id 已存在
- `.staging/session_registry.json` 不被修改

**验证点**：
- [ ] 返回明确的错误码
- [ ] 错误信息包含已存在的 session_id
- [ ] 原有数据未被覆盖

---

#### TC-008: 操作不存在的 session_id

**前置条件**：
- session_id "agent:nonexistent:123" 不存在

**测试步骤**：
```bash
pm session-complete \
  --session-id "agent:nonexistent:123" \
  --artifacts "test.md"
```

**预期结果**：
- 命令返回错误
- 错误信息明确指出 session_id 不存在
- 建议使用 `status` 命令查看所有 session

**验证点**：
- [ ] 返回明确的错误码
- [ ] 错误信息包含不存在的 session_id
- [ ] 提供有用的建议

---

#### TC-009: 空参数注册

**测试步骤**：
```bash
pm session-register \
  --session-id "" \
  --agent "architect-agent" \
  --phase "architect" \
  --label "测试"
```

**预期结果**：
- 命令返回错误
- 错误信息指出必填参数不能为空

**验证点**：
- [ ] 参数验证正确
- [ ] 错误信息明确

---

#### TC-010: 超长 label 字段

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:test:123" \
  --agent "test-agent" \
  --phase "test" \
  --label "$(python -c 'print("x" * 10000)')"
```

**预期结果**：
- 命令正常执行（或根据设计限制长度）
- label 字段正确保存（或截断）

**验证点**：
- [ ] 不会导致系统崩溃
- [ ] 数据完整性保持

---

#### TC-011: 无 artifacts 完成任务

**测试步骤**：
```bash
pm session-complete \
  --session-id "agent:test:123" \
  --artifacts
```

**预期结果**：
- 命令正常执行
- artifacts 字段为空数组

**验证点**：
- [ ] 允许无产出物完成
- [ ] 状态正确更新

---

#### TC-012: 并发注册（同一 session_id）

**前置条件**：
- 使用并发测试工具

**测试步骤**：
```bash
# 并发执行两个注册命令（同一 session_id）
pm session-register --session-id "agent:concurrent:1" ... &
pm session-register --session-id "agent:concurrent:1" ... &
wait
```

**预期结果**：
- 仅一个命令成功
- 另一个返回 "session_id 已存在" 错误
- `.staging/session_registry.json` 数据一致

**验证点**：
- [ ] 无数据损坏
- [ ] 正确处理并发冲突

---

### 3.3 异常情况测试

#### TC-013: session_registry.json 文件损坏

**前置条件**：
- `.staging/session_registry.json` 包含无效 JSON

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:test:error" \
  --agent "test" \
  --phase "test" \
  --label "测试"
```

**预期结果**：
- 命令返回错误或自动创建新文件（根据设计）
- 不会导致系统崩溃
- 错误信息明确指出 JSON 解析失败

**验证点**：
- [ ] 优雅处理文件损坏
- [ ] 提供有用的错误信息

---

#### TC-014: session_registry.json 不存在

**前置条件**：
- `.staging/session_registry.json` 不存在

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:test:new" \
  --agent "test" \
  --phase "test" \
  --label "测试"
```

**预期结果**：
- 命令自动创建新文件
- session 正确注册
- 文件结构完整

**验证点**：
- [ ] 自动创建文件
- [ ] 数据完整保存

---

#### TC-015: 磁盘空间不足

**前置条件**：
- 模拟磁盘空间不足（测试环境）

**测试步骤**：
```bash
pm session-register \
  --session-id "agent:test:disk" \
  --agent "test" \
  --phase "test" \
  --label "测试"
```

**预期结果**：
- 命令返回错误
- 错误信息明确指出磁盘空间不足
- 原有数据不被损坏

**验证点**：
- [ ] 优雅处理 I/O 错误
- [ ] 错误信息准确

---

#### TC-016: 状态转换错误（COMPLETED → RUNNING）

**前置条件**：
- session 状态为 COMPLETED

**测试步骤**：
```bash
pm session-poll \
  --session-id "agent:test:123" \
  --status "RUNNING"
```

**预期结果**：
- 命令返回错误或警告
- 状态不被修改（或根据设计允许）

**验证点**：
- [ ] 状态机转换规则正确执行
- [ ] 提供明确的错误/警告信息

---

#### TC-017: SessionMonitor 实例未初始化

**前置条件**：
- WorkflowManager 未初始化 SessionMonitor

**测试步骤**：
```bash
pm session-register ...
```

**预期结果**：
- 命令返回错误
- 错误信息指出 SessionMonitor 未初始化

**验证点**：
- [ ] 优雅处理依赖缺失
- [ ] 提供有用的调试信息

---

## 4. 实现要点

### 4.1 CLI 命令设计

新增 5 个 CLI 命令：

```python
# main.py 新增命令

# 1. session-register - 派发子任务后调用
session_register_parser = subparsers.add_parser(
    "session-register",
    help="注册新的子任务 session"
)
session_register_parser.add_argument("--session-id", required=True, help="子任务 session ID")
session_register_parser.add_argument("--agent", required=True, help="执行任务的 agent 类型")
session_register_parser.add_argument("--phase", required=True, help="所属阶段")
session_register_parser.add_argument("--label", required=True, help="任务标签")
session_register_parser.add_argument("--summary", default="", help="任务摘要")

# 2. session-poll - 轮询更新状态
session_poll_parser = subparsers.add_parser(
    "session-poll",
    help="更新子任务状态"
)
session_poll_parser.add_argument("--session-id", required=True)
session_poll_parser.add_argument("--status", choices=["RUNNING", "STUCK"], default="RUNNING")
session_poll_parser.add_argument("--progress", help="进度信息")

# 3. session-complete - 子任务完成后调用
session_complete_parser = subparsers.add_parser(
    "session-complete",
    help="标记子任务完成"
)
session_complete_parser.add_argument("--session-id", required=True)
session_complete_parser.add_argument("--artifacts", nargs="*", default=[], help="产出物路径列表")

# 4. session-fail - 子任务失败后调用
session_fail_parser = subparsers.add_parser(
    "session-fail",
    help="标记子任务失败"
)
session_fail_parser.add_argument("--session-id", required=True)
session_fail_parser.add_argument("--error", required=True, help="错误信息")
session_fail_parser.add_argument("--error-type", default="UNKNOWN", help="错误类型")

# 5. session-detect-stuck - 检测卡住的 session
session_detect_stuck_parser = subparsers.add_parser(
    "session-detect-stuck",
    help="检测超时的 session"
)
session_detect_stuck_parser.add_argument("--timeout", type=int, default=7200, help="超时秒数（默认 2 小时）")
```

### 4.2 数据结构

`.staging/session_registry.json` 新增/扩展字段：

```json
{
  "sessions": {
    "agent:architect:subagent:12345": {
      "session_id": "agent:architect:subagent:12345",
      "agent": "architect-agent",
      "phase": "architect",
      "label": "设计架构文档",
      "summary": "为 PRD 创建架构设计",
      "status": "RUNNING",
      "started_at": 1711234567.123,
      "last_update": 1711234567.123,
      "completed_at": null,
      "failed_at": null,
      "artifacts": [],
      "error": null,
      "error_type": null,
      "progress": null
    }
  }
}
```

### 4.3 状态机

```
    ┌──────────┐
    │ REGISTER │
    └─────┬────┘
          ↓
    ┌──────────┐
    │ RUNNING  │←─────┐
    └─────┬────┘      │
          │           │
    ┌─────┴─────┐     │
    ↓           ↓     │
┌──────────┐ ┌──────────┐
│COMPLETED│ │  FAILED  │
└──────────┘ └──────────┘
    ↑           ↑
    └───────────┘
```

状态转换规则：
- REGISTER → RUNNING（注册时）
- RUNNING → COMPLETED（正常完成）
- RUNNING → FAILED（失败）
- RUNNING → STUCK（超时检测）
- STUCK → RUNNING（恢复后）- *仅允许，不自动触发*
- STUCK → COMPLETED（人工确认完成）
- STUCK → FAILED（人工确认放弃）

**STUCK 转换触发条件**：

| 转换 | 触发方式 | 具体说明 |
|------|---------|---------|
| STUCK → RUNNING | CLI：`pm session-poll --session-id <id> --status RUNNING` | 人工确认 session 已恢复（如子代理重新响应） |
| STUCK → COMPLETED | CLI：`pm session-complete --session-id <id> --artifacts ...` | 人工确认任务实际已完成，直接标记 |
| STUCK → FAILED | CLI：`pm session-fail --session-id <id> --error "..."` | 人工确认任务无法恢复，标记失败后可进入重试流程 |
| STUCK（自动解除） | 超时策略：无自动解除 | STUCK 状态**不会**自动转换为其他状态，必须由人工介入 |
| STUCK + 重试 | CLI：先 `pm session-fail` 标记失败，再走 `pm retry-*` 流程 | 通过失败重派机制间接处理 |

### 4.4 并发安全

考虑 `.staging/session_registry.json` 的并发访问：

**方案 1：文件锁**
- 使用 `fcntl.flock()` 或 `portalocker` 库
- 读写前加锁，操作后释放

**方案 2：原子写入**
- 写入临时文件，然后原子 rename
- 读取时处理部分写入的情况

**建议**：使用文件锁 + 原子写入双重保障

### 4.5 错误处理

定义标准错误码：

| 错误码 | 含义 | HTTP 等价 |
|-------|------|----------|
| 0 | 成功 | 200 OK |
| 1 | 参数错误 | 400 Bad Request |
| 10 | session_id 已存在 | 409 Conflict |
| 11 | session_id 不存在 | 404 Not Found |
| 12 | 状态转换非法 | 403 Forbidden |
| 5 | 内部错误（文件 I/O 等） | 500 Internal Server Error |

### 4.6 日志记录

所有 CLI 命令执行记录日志：
- 命令名称
- 参数（脱敏敏感信息）
- 执行结果
- 时间戳

日志位置：`logs/session_monitor.log`

---

## 5. 依赖关系

### 5.1 前置依赖

- **无**：本需求为独立需求，不依赖其他需求

### 5.2 后置依赖

以下需求依赖本需求：
- **REQ-002**: RetryDispatcher CLI 集成（需要 session 状态追踪）
- **REQ-003**: advance_phase() 工作流集成（需要 session 完成事件）

---

## 6. 风险评估

### 6.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 并发写入导致数据损坏 | 中 | 高 | 实现文件锁 + 原子写入 |
| PM (LLM) 忘记调用新 CLI | 高 | 中 | 添加检查点提醒、增加日志告警 |
| 文件 I/O 错误 | 低 | 高 | 完善异常处理、定期备份 |
| 状态机转换复杂度 | 低 | 中 | 明确定义转换规则、充分测试 |

### 6.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| PM 工作流中断 | 中 | 高 | 提供状态恢复命令、渐进式部署 |
| 用户学习成本 | 中 | 低 | 完善文档、提供示例 |

### 6.3 实施风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 测试覆盖不足 | 中 | 高 | TDD 开发、要求 80%+ 覆盖率 |
| 与现有代码冲突 | 低 | 中 | Code Review、集成测试 |

---

## 7. 验收检查清单

### 7.1 功能验收

- [ ] 所有 5 个 CLI 命令可正常执行
- [ ] `.staging/session_registry.json` 数据正确更新
- [ ] `status` 命令输出包含 session 信息
- [ ] STUCK 检测功能正常

### 7.2 测试验收

- [ ] 所有正常流程测试（TC-001 ~ TC-006）通过
- [ ] 所有边界情况测试（TC-007 ~ TC-012）通过
- [ ] 所有关异常情况测试（TC-013 ~ TC-017）通过
- [ ] 单元测试覆盖率 ≥ 80%
- [ ] 集成测试通过

### 7.3 文档验收

- [ ] CLI 命令帮助信息完整
- [ ] SKILL.md 更新（如适用）
- [ ] 错误码文档完整

### 7.4 性能验收

- [ ] 单次 CLI 命令执行时间 < 500ms
- [ ] 100 个 session 时 `status` 命令执行时间 < 2s

---

## 8. 交付物

1. **代码**：
   - `src/main.py`（新增 5 个 CLI 命令）
   - `src/core/session_monitor.py`（如有修改）

2. **测试**：
   - `tests/test_session_monitor_cli.py`（单元测试）
   - `tests/integration/test_session_workflow.py`（集成测试）

3. **文档**：
   - CLI 命令帮助信息
   - 错误码说明文档

---

_需求编号: REQ-001 | 版本: v1.0 | 日期: 2026-03-23_
