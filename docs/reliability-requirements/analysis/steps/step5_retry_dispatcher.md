# Step 5: RetryDispatcher + STUCK 检测完善

## 项目背景

VRT Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发（PM/BA/SA/Dev&QA）。本次增强构建不依赖 PM 自觉性的可靠协作机制。

**当前问题**：
- 子 Agent 执行异常（卡死/失败）后无恢复路径
- API 响应慢或执行耗时命令导致卡死，无超时检测
- 输出截断、API 限流导致失败，无重试机制

**解决方案**：RetryDispatcher 负责失败分类和重派决策，SessionMonitor 的 STUCK 检测负责自动发现卡死任务。

**整体架构**：6 个 Step 逐步实现。本 Step 是第 5 步。

## 本 Step 目标

1. 完善 SessionMonitor 的 `poll_and_update()` 和 `detect_stuck_sessions()` 完整逻辑（Step 1 留了 stub）
2. 创建 `RetryDispatcher` 类，实现失败分类和重派决策
3. 构建人工介入通知

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/core/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |
| 需修改的文件 | `src/core/session_monitor.py`（Step 1 产出，完善 poll/detect） |

## 依赖模块接口摘要

### Step 1 SessionMonitor（已实现，需完善）

```python
class SessionMonitor:
    STUCK_THRESHOLDS = {
        "analyst-agent":   10 * 60,
        "architect-agent": 20 * 60,
        "devops-agent":    40 * 60,
        "_default":        30 * 60,
    }
    MAX_RETRIES = 1
    
    # 已完整实现：register_session, mark_completed, mark_failed,
    #             get_session, get_running_sessions, get_summary,
    #             can_retry, record_retry
    
    # 需要完善的 stub：
    def poll_and_update(self, sessions_list_result: List[Dict]) -> List[Dict]:
        """当前是空 stub，需完善为完整实现"""
    
    def detect_stuck_sessions(self) -> List[Dict]:
        """当前是空 stub，需完善为完整实现"""
```

## 完整接口定义：RetryDispatcher

```python
@dataclass
class RetryDecision:
    """重派决策"""
    should_retry: bool
    backoff_seconds: int
    enhanced_task: str        # 增强后的任务指令（包含失败原因、特别提示）
    reason: str               # 决策原因说明

class RetryDispatcher:
    """
    失败重派调度器。
    负责失败分类、重试决策、增强指令构建、人工通知。
    """
    
    BACKOFF_STRATEGY = [60]   # 只重试 1 次，退避 60 秒
    MAX_RETRIES = 1           # 与 SessionMonitor.MAX_RETRIES 保持一致
    
    # 截断检测关键词
    TRUNCATION_MARKERS = ["[TRUNCATED]", "... [输出被截断]", "... [截断]",
                          "Output truncated", "响应被截断"]
    
    # API 限流检测关键词
    RATE_LIMIT_PATTERNS = ["rate limit", "429", "too many requests"]
    
    def __init__(self, session_monitor: SessionMonitor, logger=None): ...
    
    def classify_failure(self, output: str = None, session_id: str = None) -> str:
        """
        分类失败原因 → 返回 FailureType value (str)
        
        优先级：
        1. 已有 failureType（从 session 记录读取）→ 直接返回
        2. API 限流 → API_RATE_LIMIT
        3. 截断 → TRUNCATED
        4. 默认 → TIMEOUT
        
        截断判定：
        - 末尾 100 字符含截断标记
        - 代码块未闭合（``` 数量奇数）
        - 文件内容过短（< 200 字节）
        """
    
    def should_retry(self, session_id: str) -> Tuple[bool, str]:
        """
        判断是否应该重试。
        
        Returns: (should_retry, reason)
        - retryCount < MAX_RETRIES → (True, "尚有重试机会")
        - retryCount >= MAX_RETRIES → (False, "已达到最大重试次数")
        - session 不存在 → (False, "Session 不存在")
        """
    
    def prepare_retry(self, session_id: str, original_task: str,
                      output: str = None) -> RetryDecision:
        """
        准备重派决策。
        
        流程：
        1. 检查 should_retry()
        2. classify_failure() 分类
        3. 构建 enhanced_task（失败原因 + 特别提示 + 原始任务）
        4. 确定退避时间
        
        enhanced_task 模板见下方
        """
    
    def build_human_notification(self, session_id: str,
                                 project_name: str) -> str:
        """
        构建人工介入通知（重试超限时使用）。
        包含完整失败历史和可选操作。
        
        通知模板见下方
        """
```

## 重派发指令模板（完整）

```python
RETRY_TASK_TEMPLATE = """【重试任务 - 第 {attempt} 次尝试】

上次执行因 [{failure_type}] 未完成。

【失败原因】
- {specific_reason}

【上次已完成的产出】
{completed_artifacts}

{extra_hint}

【本次指令】
请从断点继续或重新开始，避免重复已完成部分。

【原始任务】
{original_task}
"""
```

**extra_hint 根据 failure_type 不同**：
- TRUNCATED：`⚠️ 特别提示：上次输出被截断，请确保输出完整，不要在中途截断。如果内容过长，请分步骤产出。`
- API_RATE_LIMIT：`⚠️ 特别提示：上次因 API 限流失败，系统已自动等待退避时间。`
- TIMEOUT：`⚠️ 特别提示：上次执行超时，请优先完成核心任务，减少非必要操作。`
- UNKNOWN：空字符串

## 人工介入通知模板（完整）

```python
HUMAN_NOTIFICATION_TEMPLATE = """🚨 【流程挂起】子任务重试超限

项目：{project_name}
阶段：{phase}
子 Agent：{agent_id}
任务标签：{label}

失败历史：
{failure_history}

请人类专家介入处理：
1. 手动检查子 Agent 执行日志
2. 调整任务指令后重新派发
3. 或取消当前任务，跳过该阶段
"""
```

**failure_history 格式**：
```
- 第 1 次尝试：2026-03-18T10:00:00Z - TIMEOUT（执行超时）
- 第 2 次尝试：2026-03-18T10:05:00Z - TRUNCATED（输出截断）
```

## poll_and_update 完整实现规格

```python
def poll_and_update(self, sessions_list_result: List[Dict]) -> List[Dict]:
    """
    轮询 sessions_list 结果，更新 registry，返回状态变更事件。
    
    sessions_list_result 格式（来自 OpenClaw sessions_list API）:
    [
        {
            "sessionKey": "agent:analyst-agent:subagent:xxx",
            "status": "completed | failed | running | ...",
            "label": "任务标签",
            ...
        }
    ]
    
    处理逻辑：
    1. 遍历平台返回的 sessions
    2. 通过 sessionKey 匹配 registry 中的 sessionId
    3. 匹配到 → 更新 lastActivityAt
    4. 如果平台状态变化（如从 RUNNING 变为 completed）:
       a. 生成 SessionEvent
       b. 更新 registry status
       c. 如果 completed → 设置 completedAt
       d. 如果 failed → 设置 lastError
    5. 未匹配到 → 忽略（不报错）
    6. 更新 statistics
    
    事件格式：
    {
        "event_type": "COMPLETED | FAILED",
        "session_id": "string",
        "agent_id": "string",
        "label": "string",
        "timestamp": "ISO8601",
        "reason": "string | null"
    }
    """
```

## detect_stuck_sessions 完整实现规格

```python
def detect_stuck_sessions(self) -> List[Dict]:
    """
    按角色差异化阈值检测 STUCK session。
    
    处理逻辑：
    1. 遍历所有 RUNNING 和 SPAWNED 状态的 session
    2. 根据 agentId 从 STUCK_THRESHOLDS 获取阈值（无匹配用 _default）
    3. 计算 idle_seconds = (now - lastActivityAt).total_seconds()
    4. idle_seconds > threshold → 标记 STUCK:
       a. status = STUCK
       b. failureType = TIMEOUT
       c. lastError = f"STUCK: idle for {idle_seconds/60:.0f}min (threshold: {threshold/60:.0f}min)"
    5. 已 COMPLETED / FAILED / STUCK / CANCELLED 的不检测
    6. 更新 statistics
    7. 返回新标记的 STUCK session 列表
    """
```

## 关键约束

1. **零外部依赖**
2. **时间比较**：用 `datetime.fromisoformat(ts_str.replace('Z', '+00:00'))` 解析 ISO8601
3. **poll_and_update 是幂等的**：多次调用同一结果不会重复产生事件
4. **STUCK 检测是幂等的**：已 STUCK 的不会重复标记
5. **classify_failure 优先用已有 failureType**：避免重复分类

## 测试用例（35 条，必须全部通过）

### TC-002: poll_and_update（7 条）

| # | 用例 | 输入 | 预期 |
|---|------|------|------|
| 002-1 | 平台返回 completed | status="completed" | COMPLETED, completedAt 设置 |
| 002-2 | 平台返回 failed | status="failed" | FAILED, lastError |
| 002-3 | 状态变化事件 | RUNNING→COMPLETED | 1 个事件 |
| 002-4 | 多个同时变化 | 2 个变 COMPLETED | 2 个事件 |
| 002-5 | 无变化 | 状态一致 | 空列表 |
| 002-6 | 未知 session | 不存在的 key | 忽略不报错 |
| 002-7 | lastActivityAt 更新 | RUNNING session | 时间更新 |

### TC-003: detect_stuck_sessions（11 条）

| # | 用例 | 输入 | 预期 |
|---|------|------|------|
| 003-1 | BA 超 10min | analyst, 11min | STUCK, TIMEOUT |
| 003-2 | BA 9min | analyst, 9min | 不标记 |
| 003-3 | SA 超 20min | architect, 21min | STUCK |
| 003-4 | SA 19min | architect, 19min | 不标记 |
| 003-5 | Dev 超 40min | devops, 41min | STUCK |
| 003-6 | Dev 39min | devops, 39min | 不标记 |
| 003-7 | 未知角色默认 30min | unknown, 31min | STUCK |
| 003-8 | 已 COMPLETED | 很久前 | 不标记 |
| 003-9 | 已 STUCK | 很久前 | 不重复标记 |
| 003-10 | 多个同时 STUCK | 2 个超时 | 2 条, statistics.stuck=2 |
| 003-11 | idle 时长记录 | 35min | lastError 含 "35min" |

### TC-016: 失败分类（9 条）

| # | 用例 | 预期 failureType |
|---|------|-----------------|
| 016-1 | 输出为空 | TIMEOUT |
| 016-2 | 含 "rate limit" | API_RATE_LIMIT |
| 016-3 | 含 "429" | API_RATE_LIMIT |
| 016-4 | 含 "too many requests" | API_RATE_LIMIT |
| 016-5 | 末尾截断标记 | TRUNCATED |
| 016-6 | 未闭合代码块（奇数 ```） | TRUNCATED |
| 016-7 | 过短（2 字节） | TRUNCATED |
| 016-8 | 已有 failureType | 使用已有（不重新分类） |
| 016-9 | 未知原因 | TIMEOUT（默认） |

### TC-017: 重派决策（8 条）

| # | 用例 | 预期 |
|---|------|------|
| 017-1 | 首次失败 | should_retry=True, backoff=60s |
| 017-2 | 已重试 1 次 | should_retry=False |
| 017-3 | TRUNCATED 指令 | enhanced_task 含"请确保输出完整" |
| 017-4 | API_RATE_LIMIT | backoff=60s |
| 017-5 | 指令含原始任务 | enhanced_task 末尾含原始 task |
| 017-6 | 指令含失败原因 | enhanced_task 含 failureType |
| 017-7 | 人工通知含历史 | 2 条失败记录 |
| 017-8 | 通知含可选操作 | "跳过/修改指令/取消/查看日志" |

## TDD 流程

1. 读取 Step 1 产出的 `session_monitor.py`，了解现有实现
2. **先写测试**：
   - 追加 TC-002, TC-003 到 `test_session_monitor.py`
   - 新建 `test_retry_dispatcher.py`（TC-016, TC-017）
3. **再完善实现**：
   - 修改 `session_monitor.py` 的 poll_and_update / detect_stuck
   - 新建 `retry_dispatcher.py`
4. 运行全量测试：
```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/ -v
```

## 产出物

| 文件 | 操作 |
|------|------|
| `src/core/session_monitor.py` | 完善 poll_and_update, detect_stuck_sessions |
| `src/core/retry_dispatcher.py` | 新建 |
| `tests/test_reliability/test_session_monitor.py` | 追加 TC-002, TC-003 |
| `tests/test_reliability/test_retry_dispatcher.py` | 新建 |

## 上下文参考

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§3.4 RetryDispatcher）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§8 失败重派需求）
- Step 1 SessionMonitor：`steps/step1_session_monitor.md`
- 全部测试用例：`04_test_cases.md`（TC-002, 003, 016, 017）
