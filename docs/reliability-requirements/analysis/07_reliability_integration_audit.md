# 可靠性模块集成审核报告

> 版本：v1.1 | 日期：2026-03-23 | 作者：Code Review
>
> **v1.1 更新**：根据审核反馈修正 §1.1、§3.1 问题现象描述，修正 §4.4 对比表，补充 §5.4-5.5 细微差别说明

---

## 1. 审核背景

### 1.1 触发原因

在审核 PR `feat/reliability-6steps` 时，发现 `main.py` 中 `approve` 命令存在以下问题：

- **问题现象**：`approve` 命令的产出物发现失败，导致审核被阻断
- **问题根因**（叠加效应）：
  1. `workflow_state.json` 的 `artifacts` 字段常为空（新流程未走 `submit_artifact()`）
  2. `discovery` 阶段路径配置错误（`docs/reviews` → 实际应为 `reviews`）
  3. 修复前的逻辑是先读 `artifacts`、再扫磁盘；两者都失败
- **问题本质**：数据源常空 + 路径错误 叠加导致的**双重失效**

### 1.2 审核目标

举一反三，排查所有新增可靠性模块是否存在类似问题：

1. 新增代码是否正确集成原有流程？
2. 新增字段是否有写入和读取的完整链路？
3. SKILL.md 中的协议是否有代码级硬约束？

---

## 2. 审核范围

| 模块 | 文件 | 状态 |
|-----|------|------|
| SessionMonitor | `src/core/session_monitor.py` | 新增 |
| OutputProbe | `src/core/probe.py` | 新增 |
| ReviewEngine | `src/core/review_engine.py` | 新增 |
| RetryDispatcher | `src/core/retry_dispatcher.py` | 新增 |
| WorkflowManager 扩展 | `src/core/workflow.py` | 修改 |
| CLI 集成 | `src/main.py` | 修改 |

---

## 3. 已修复问题

### 3.1 `artifacts` 字段与物理路径双重失效

**问题描述**：

修复前的 `approve` 命令逻辑是：
1. 先遍历 `wf.state["artifacts"]`
2. 如果仍为空，再扫磁盘

**实际失败原因是叠加效应**：
- `artifacts` 字段常为空（新流程未调用 `submit_artifact()`）
- `discovery` 阶段路径配置错误（`docs/reviews` 而非 `reviews`）
- 导致两步都失败，产出物无法被发现

**影响**：

- 新流程：`artifacts` 为空，依赖磁盘扫描，但路径错误
- 原有流程：如果使用 `submit_artifact()` 注册，可以被发现
- 实际场景：两者都失败

**修复方案**：

物理暂存优先 + 再合并 legacy artifacts + 修正路径：

```python
# 1) 物理目录优先（新流程）
if artifact_dir.exists():
    for pattern in phase_config["patterns"]:
        for p in artifact_dir.glob(pattern):
            _add_review_path(p)

# 2) 兼容 workflow_state.json（原有流程）
if "artifacts" in wf.state:
    for artifact_name, artifact_info in wf.state["artifacts"].items():
        # 类型匹配 + 路径去重
        ...
```

**修复位置**：`main.py:241-263`

**修复状态**：✅ 已修复

---

### 3.2 `discovery` 阶段路径配置错误

**问题描述**：

```python
"discovery": {
    "patterns": ["*.md"],
    "dir": "docs/reviews",  # ❌ 错误路径
    "type": "review"
}
```

实际产出物在 `.staging/reviews/`，而不是 `.staging/docs/reviews/`。

**修复方案**：

```python
"discovery": {
    "patterns": ["*.md"],
    "dir": "reviews",  # ✅ 正确路径
    "type": "review"
}
```

**修复位置**：`main.py:211-215`

**修复状态**：✅ 已修复

---

## 4. 待修复问题

### 4.1 `SessionMonitor` 核心方法未被 CLI 调用 🔴 高风险

**问题描述**：

`SessionMonitor` 已初始化在 `WorkflowManager` 中，但核心方法没有 CLI 入口。

**SKILL.md 协议要求 vs 实际情况**：

| 方法 | SKILL.md 要求 | CLI 入口 | 实际调用 |
|-----|--------------|---------|---------|
| `register_session()` | PM 派发后**必须**调用 | ❌ 无 | ❌ 无 |
| `poll_and_update()` | PM 收到汇报后**必须**调用 | ❌ 无 | ❌ 无 |
| `mark_completed()` | 子代理完成后**必须**调用 | ❌ 无 | ❌ 无 |
| `mark_failed()` | 检测到失败后**必须**调用 | ❌ 无 | ❌ 无 |
| `detect_stuck_sessions()` | 定期调用 | ❌ 无 | ⚠️ 仅 `get_summary()` 内部 |
| `get_summary()` | `status` 命令 | ✅ 有 | ✅ 有 |

**影响**：

- Session 生命周期管理完全失效
- 无法追踪子任务状态
- STUCK 检测仅被动触发（用户调用 `status` 时）

**代码位置**：

- 定义：`src/core/session_monitor.py:174-498`
- 初始化：`src/core/workflow.py:55`
- 调用点：无

**建议修复方案**：

```python
# main.py 新增命令

# session register - 派发子任务后调用
session_register_parser = subparsers.add_parser("session-register")
session_register_parser.add_argument("--session-id", required=True)
session_register_parser.add_argument("--agent", required=True)
session_register_parser.add_argument("--phase", required=True)
session_register_parser.add_argument("--label", required=True)
session_register_parser.add_argument("--summary", default="")
# 调用: wf.session_monitor.register_session(...)

# session complete - 子任务完成后调用
session_complete_parser = subparsers.add_parser("session-complete")
session_complete_parser.add_argument("--session-id", required=True)
session_complete_parser.add_argument("--artifacts", nargs="*", default=[])
# 调用: wf.session_monitor.mark_completed(...)

# session poll - 轮询更新状态
session_poll_parser = subparsers.add_parser("session-poll")
# 调用: wf.session_monitor.poll_and_update(sessions_list_result)
```

---

### 4.2 `RetryDispatcher` 核心方法未被调用 🔴 高风险

**问题描述**：

`RetryDispatcher` 已初始化在 `WorkflowManager` 中，但核心方法没有 CLI 入口。

**SKILL.md 协议要求 vs 实际情况**：

| 方法 | SKILL.md 要求 | CLI 入口 | 实际调用 |
|-----|--------------|---------|---------|
| `classify_failure()` | 失败分类 | ❌ 无 | ❌ 无 |
| `should_retry()` | 重试决策 | ❌ 无 | ⚠️ `recover_state()` 内部 |
| `prepare_retry()` | 重派执行 | ❌ 无 | ❌ 无 |
| `build_human_notification()` | 人工介入 | ❌ 无 | ❌ 无 |

**影响**：

- 失败重派机制完全失效
- 无法自动重试失败任务
- 无法生成人工介入通知

**代码位置**：

- 定义：`src/core/retry_dispatcher.py:85-345`
- 初始化：`src/core/workflow.py:57`
- 调用点：仅 `recover_state()` 内部（约 `workflow.py:524`；`recover_state()` 无 CLI 入口，整条链路未激活）

**建议修复方案**：

```python
# main.py 新增命令

# retry prepare - 准备重派
retry_prepare_parser = subparsers.add_parser("retry-prepare")
retry_prepare_parser.add_argument("--session-id", required=True)
retry_prepare_parser.add_argument("--original-task", required=True)
# 调用: wf.retry_dispatcher.prepare_retry(...)

# retry notify - 生成人工通知
retry_notify_parser = subparsers.add_parser("retry-notify")
retry_notify_parser.add_argument("--session-id", required=True)
# 调用: wf.retry_dispatcher.build_human_notification(...)
```

---

### 4.3 `workflow.py` 新增方法未被调用 🟡 中风险

**问题描述**：

Step 6 新增的 `WorkflowManager` 方法没有被任何 CLI 命令调用。

| 方法 | 用途 | CLI 入口 | 实际调用 |
|-----|------|---------|---------|
| `get_current_state()` | 获取当前状态 | ❌ 无 | ❌ 无 |
| `recover_state()` | 状态恢复策略 | ❌ 无 | ❌ 无 |
| `advance_phase()` | 推进阶段 + checkpoint | ❌ 无 | ❌ 无 |

**影响**：

- PM 中断后无法恢复状态
- 阶段流转不记录 checkpoint
- 状态恢复机制失效

**代码位置**：

- 定义：`src/core/workflow.py:428-598`
- 调用点：无

**建议修复方案**：

```python
# main.py 新增命令

# state get - 获取当前状态
state_get_parser = subparsers.add_parser("state-get")
# 调用: wf.get_current_state()

# state recover - 状态恢复策略
state_recover_parser = subparsers.add_parser("state-recover")
# 调用: wf.recover_state()

# phase advance - 推进阶段
phase_advance_parser = subparsers.add_parser("phase-advance")
phase_advance_parser.add_argument("--phase", required=True)
phase_advance_parser.add_argument("--session-id")
# 调用: wf.advance_phase(...)
```

**或者在现有命令中内嵌**：

```python
# approve 命令中，审核通过后自动调用
if all_passed:
    # 写入 approval_history.json 后
    wf.advance_phase(new_phase=args.phase, session_id="manual", ...)
```

---

### 4.4 `workflow_state.json` 新增字段无写入 🟡 中风险

**问题描述**：

Step 6 新增的字段在 `_load_state()` 中有初始化，但主流程不会写入。

| 字段 | 初始化位置 | 写入位置 | 写入触发条件 |
|-----|-----------|---------|-------------|
| `current_phase` | workflow.py:112/143 | `advance_phase()` | ❌ 方法未调用 |
| `current_session_id` | workflow.py:113/143 | `advance_phase()` | ❌ 方法未调用 |
| `checkpoints` | workflow.py:115/143 | `advance_phase()` | ❌ 方法未调用 |

**影响**：

- 这些字段始终保持初始值
- 状态恢复机制无法工作
- 审计追踪缺失

**与 `artifacts` 字段问题对比**：

| 对比项 | `artifacts` 字段 | 新增字段 |
|-------|-----------------|---------|
| 初始化 | ✅ 有 | ✅ 有 |
| 写入 | ✅ `submit_artifact()` | ❌ 无（方法未调用） |
| 读取 | ⚠️ 有读，但常为空；且曾依赖错误子路径导致回退扫描失败 | ❌ 无（方法未调用） |
| 影响 | 产出物发现失败（叠加效应） | 状态恢复失效 |

---

## 5. 问题根因分析

### 5.1 根因：软约束 vs 硬约束

所有问题的根因相同：

```
┌─────────────────────────────────────────────────────────────┐
│                    SKILL.md (协议层)                         │
│   "PM **必须**调用 SessionMonitor.register_session()"       │
│                        ↓                                     │
│              这是软约束，不是硬约束                          │
│                        ↓                                     │
│    PM (LLM) 可以忽略、忘记、或不知道要调用                   │
│                        ↓                                     │
│              可靠性机制完全失效                              │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 AI 代码生成的特点

| 特点 | 表现 |
|-----|------|
| **模块化完成度高** | 每个类的方法实现完整 |
| **集成完成度低** | CLI 入口缺失 |
| **文档完成度高** | SKILL.md 协议描述完整 |
| **代码-文档一致度低** | 协议要求与代码实现脱节 |

### 5.3 与原工程设计的差异

原工程设计原则（来自 `02_architecture.md`）：

> **硬约束优于软协议**：关键路径上的校验由 Python 代码执行，而非 LLM 自觉

实际情况：

| 设计要求 | 实际情况 |
|---------|---------|
| 硬约束优于软协议 | ⚠️ 部分实现：ReviewEngine 有硬约束（`approve` 路径会调用 `run_review`），但 Session/Retry/Phase 仍偏软 |
| 状态外置化 | ✅ 已实现 |
| 模块化 | ✅ 已实现 |
| 渐进式 | ⚠️ 模块独立但未集成 |

### 5.4 审计范围说明

本审计范围是 `project-manager` 包内。关于「硬约束」的实现路径：

1. **CLI 命令**：本文档建议的主要路径
2. **OpenClaw/PM 包装层**：可能在包外有调用入口（如插件/脚本）

若要断言「全系统无任何调用」，需要进一步检查 OpenClaw 平台层。

### 5.5 STUCK 检测说明

`detect_stuck_sessions()` 并非「完全不执行」，而是**被动触发**：

- 用户执行 `pm status` → `get_summary()` → `detect_stuck_sessions()`
- 缺少的是**定时/独立 poll CLI** 或 **主动轮询机制**

---

## 6. 风险等级总结

| 风险点 | 风险等级 | 影响 | 状态 |
|-------|---------|------|------|
| 产出物发现失败（`artifacts` 常空 + discovery 路径错误，叠加） | 🟢 已修复 | - | ✅ |
| `discovery` 路径错误 | 🟢 已修复 | - | ✅ |
| `SessionMonitor` 核心方法未调用 | 🔴 高 | Session 生命周期管理失效 | ❌ 待修复 |
| `RetryDispatcher` 核心方法未调用 | 🔴 高 | 失败重派机制失效 | ❌ 待修复 |
| `advance_phase()` 未调用 | 🟡 中 | 阶段流转 + checkpoint 不记录 | ❌ 待修复 |
| `workflow_state.json` 新字段无写入 | 🟡 中 | 状态恢复机制失效 | ❌ 待修复 |

---

## 7. 修复优先级建议

### P0 - 必须修复（核心功能失效）

1. **SessionMonitor CLI 集成**
   - 添加 `session-register` 命令
   - 添加 `session-complete` 命令
   - 添加 `session-poll` 命令

2. **RetryDispatcher CLI 集成**
   - 添加 `retry-prepare` 命令
   - 添加 `retry-notify` 命令

### P1 - 建议修复（功能不完整）

3. **WorkflowManager 扩展方法集成**
   - 添加 `state-get` 命令
   - 添加 `state-recover` 命令
   - 添加 `phase-advance` 命令（或在 `approve` 中内嵌）

### P2 - 可选优化

4. **文档与代码一致性**
   - 更新 SKILL.md，明确哪些是 CLI 命令，哪些是 API
   - 添加 CLI 命令速查表

---

## 8. 附录：数据流分析

### 8.1 Session 生命周期（设计 vs 实际）

```
【设计流程】
sessions_spawn → register_session() → [RUNNING]
                                          ↓
                                    poll_and_update()
                                          ↓
                              COMPLETED / FAILED / STUCK
                                          ↓
                         mark_completed() / mark_failed()

【实际流程】
sessions_spawn → ❌ 无 register
                    ↓
                 [状态不可见]
                    ↓
              ❌ 无 poll_and_update
                    ↓
              ❌ 无 mark_completed/failed
```

### 8.2 失败重派流程（设计 vs 实际）

```
【设计流程】
FAILED/STUCK → classify_failure() → should_retry()
                                           ↓
                              Yes → prepare_retry() → sessions_spawn
                              No → build_human_notification() → 通知人类

【实际流程】
FAILED/STUCK → ❌ 无 classify_failure
                    ↓
              ❌ 无 should_retry
                    ↓
              ❌ 无 prepare_retry
                    ↓
              任务丢失（无重试、无通知）
```

### 8.3 阶段流转流程（设计 vs 实际）

```
【设计流程】
approve → review → all_passed → 写 approval_history.json
                                           ↓
                                   advance_phase()
                                           ↓
                                   写 workflow_state.json
                                   (current_phase, checkpoint)

【实际流程】
approve → review → all_passed → 写 approval_history.json
                                           ↓
                                   ❌ 无 advance_phase
                                           ↓
                                   workflow_state.json 新字段不更新
```

---

## 9. 结论

本次审核发现，新增的可靠性模块存在**设计与实现脱节**的问题：

1. **模块本身实现完整**：SessionMonitor、RetryDispatcher、ReviewEngine 等类的功能完备
2. **CLI 集成严重缺失**：核心方法没有 CLI 入口，依赖 PM (LLM) 自觉调用
3. **与原流程存在割裂**：新增字段无写入链路，新增方法无调用入口

**建议**：按照 P0/P1/P2 优先级，逐步补充 CLI 集成，将软约束转化为硬约束。

---

_版本: v1.1 | 日期: 2026-03-23_
