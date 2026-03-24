# Step 1: SessionMonitor 核心类

## 项目背景

VRT（虚拟研发团队）Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发：

- **PM（主 Agent）**：通过 `sessions_spawn` 编排子 Agent，管理研发流水线
- **BA（analyst-agent）**：需求分析，产出 PRD
- **SA（architect-agent）**：系统设计、代码评审
- **Dev & QA（devops-agent）**：功能实现和测试验证

**本次增强目标**：构建不依赖 PM 自觉性的可靠协作机制。当前 `workflow_state.json` 只记录 artifact 状态，不记录 session 生命周期；PM 对话轮次多后丢失上下文，子 Agent 卡死/失败无感知无恢复。

**整体架构**：新增 3 个核心模块（SessionMonitor、OutputProbe、ReviewEngine）+ 1 个调度模块（RetryDispatcher），通过 CLI 门禁将审核从"PM 自觉行为"变为"代码级硬约束"。

**本项目共 6 个 Step，本 Step 是第 1 步，是一切的基础。**

## 本 Step 目标

创建 `SessionMonitor` 类，管理 `session_registry.json` 的 CRUD 操作。

**本 Step 不需要**实现完整的 `poll_and_update()` 和 `detect_stuck_sessions()`（Step 5 完善），只需要接口签名和基础结构。但注册、状态变更、查询、重试控制必须完整可用。

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/core/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |
| 现有代码参考 | `skills/project-manager/src/core/workflow.py`（风格参考） |
| 现有代码参考 | `skills/project-manager/src/core/healer.py`（风格参考） |

## 完整数据结构：session_registry.json

**路径**：`${PROJECT_STAGING_DIR}/session_registry.json`

```json
{
  "schema_version": "1.0",
  "project_id": "AgentEngine-dev",
  "updated_at": "2026-03-18T10:30:00Z",
  "sessions": [
    {
      "sessionId": "string (OpenClaw 返回的会话 ID)",
      "agentId": "analyst-agent | architect-agent | devops-agent",
      "phase": "requirement | design | dev | test",
      "label": "string (任务标签，便于人类识别)",
      "taskSummary": "string (原始任务摘要，前200字)",
      "spawnedAt": "ISO8601 UTC (如 2026-03-18T10:00:00Z)",
      "lastActivityAt": "ISO8601 UTC (每次轮询更新)",
      "completedAt": "ISO8601 UTC | null (完成时设置)",
      "status": "SPAWNED | RUNNING | COMPLETED | STUCK | FAILED | RETRYING | CANCELLED",
      "failureType": "TIMEOUT | TRUNCATED | API_RATE_LIMIT | UNKNOWN | null",
      "retryCount": 0,
      "retryHistory": [
        {
          "attempt": 1,
          "reason": "TIMEOUT | TRUNCATED | API_RATE_LIMIT | UNKNOWN",
          "retriedAt": "ISO8601 UTC",
          "newSessionId": "string (重试的新 session ID)"
        }
      ],
      "expectedArtifacts": ["path/to/artifact.md"],
      "actualArtifacts": ["path/to/artifact.md"],
      "parentId": "string | null (重试时指向原始 session)"
    }
  ],
  "statistics": {
    "total": 2,
    "running": 1,
    "completed": 0,
    "stuck": 0,
    "failed": 0
  }
}
```

**字段约束**：
- `taskSummary` 超过 200 字自动截断
- `statistics` 每次 CRUD 操作后自动重新计算
- `updated_at` 每次写入时自动更新
- registry 文件不存在时自动创建

## 完整接口定义

```python
class SessionStatus(str, Enum):
    SPAWNED = "SPAWNED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    STUCK = "STUCK"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    CANCELLED = "CANCELLED"

class FailureType(str, Enum):
    TIMEOUT = "TIMEOUT"
    TRUNCATED = "TRUNCATED"
    API_RATE_LIMIT = "API_RATE_LIMIT"
    UNKNOWN = "UNKNOWN"

class SessionMonitor:
    """
    子任务生命周期监控器。
    负责注册、轮询更新、STUCK 检测、状态持久化。
    """
    
    STUCK_THRESHOLDS = {
        "analyst-agent":   10 * 60,   # BA: 10 分钟
        "architect-agent": 20 * 60,   # SA: 20 分钟
        "devops-agent":    40 * 60,   # Dev/QA: 40 分钟
        "_default":        30 * 60,   # 默认: 30 分钟
    }
    MAX_RETRIES = 1
    
    def __init__(self, project_staging_dir: Path, logger=None):
        """初始化。如果 session_registry.json 不存在则自动创建。"""
    
    # ── 写入 ──
    def register_session(
        self,
        session_id: str,
        agent_id: str,
        phase: str,
        label: str,
        task_summary: str = "",
        expected_artifacts: Optional[List[str]] = None,
        parent_id: Optional[str] = None
    ) -> Dict:
        """
        注册新 session（sessions_spawn 成功后调用）。
        
        自动设置：
        - status = SPAWNED
        - spawnedAt = lastActivityAt = 当前时间
        - retryCount = 0, retryHistory = [], actualArtifacts = []
        - taskSummary 截断为前 200 字
        
        Returns: 新创建的 session 字典
        """
    
    # ── 轮询（本 Step 只写 stub，Step 5 完善）──
    def poll_and_update(self, sessions_list_result: List[Dict]) -> List[Dict]:
        """
        轮询后更新状态，返回状态变更事件列表。
        
        事件格式：
        {
            "event_type": "COMPLETED | FAILED | STUCK",
            "session_id": "string",
            "agent_id": "string",
            "label": "string",
            "reason": "string | null"
        }
        
        本 Step 实现：返回空列表即可（stub）。
        """
    
    # ── STUCK 检测（本 Step 只写 stub，Step 5 完善）──
    def detect_stuck_sessions(self) -> List[Dict]:
        """
        检测并标记 STUCK 的 session（按角色差异化阈值）。
        
        本 Step 实现：返回空列表即可（stub）。
        """
    
    # ── 状态变更 ──
    def mark_completed(
        self,
        session_id: str,
        artifacts: Optional[List[str]] = None
    ) -> Optional[Dict]:
        """
        标记 session 完成。
        设置：status=COMPLETED, completedAt=当前时间
        如果传入 artifacts，更新 actualArtifacts。
        找不到 session 返回 None。
        """
    
    def mark_failed(
        self,
        session_id: str,
        failure_type: str,
        reason: str
    ) -> Optional[Dict]:
        """
        标记 session 失败。
        设置：status=FAILED, failureType, lastError
        追加一条记录到 retryHistory（含 timestamp, failureType, reason, retryCount）。
        找不到 session 返回 None。
        """
    
    # ── 查询 ──
    def get_session(self, session_id: str) -> Optional[Dict]:
        """获取单个 session 完整记录。找不到返回 None。"""
    
    def get_running_sessions(self) -> List[Dict]:
        """获取所有 status 为 RUNNING 或 SPAWNED 的 session。"""
    
    def get_summary(self) -> Dict:
        """
        获取统计摘要。
        Returns:
        {
            "statistics": { "total": N, "running": N, "completed": N, "stuck": N, "failed": N },
            "stuck_sessions": [{"sessionId": "...", "label": "...", "agentId": "..."}],
            "failed_sessions": [{"sessionId": "...", "label": "...", "lastError": "..."}]
        }
        """
    
    # ── 重试控制 ──
    def can_retry(self, session_id: str) -> bool:
        """
        检查是否可以重试。
        retryCount < MAX_RETRIES(1) → True，否则 False。
        找不到 session 返回 False。
        """
    
    def record_retry(
        self,
        old_session_id: str,
        new_session_id: str,
        reason: str
    ) -> None:
        """
        记录重试。
        旧 session：retryCount += 1, status = RETRYING
        retryHistory 新增：{ attempt, reason, retriedAt, newSessionId }
        更新 statistics。
        找不到旧 session 则静默忽略。
        """
```

## 关键约束

1. **零外部依赖**：仅用 Python 标准库（pathlib, json, fcntl, datetime, enum, logging, typing, dataclasses）
2. **文件锁**：读用 `fcntl.fLOCK_SH`，写用 `fcntl.FLOCK_EX`，操作完释放
3. **时间戳**：`datetime.utcnow().isoformat() + "Z"`，UTC 时区
4. **statistics 自动更新**：每次 register/mark/record 后重新计算
5. **类型安全**：SessionStatus 和 FailureType 用 Enum，比较时用 `.value`

## 代码风格参考

请先读取以下文件了解现有代码风格：
- `/home/ubuntu/virtual-rnd-team/skills/project-manager/src/core/healer.py`
- `/home/ubuntu/virtual-rnd-team/skills/project-manager/src/core/workflow.py`

**风格要点**：
- 类和方法有 docstring（中文）
- 使用 logging 模块记录操作日志
- Path 使用 pathlib
- JSON 操作带缩进 `indent=2, ensure_ascii=False`

## 测试用例（22 条，必须全部通过）

### TC-001: register_session（9 条）

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 001-1 | 正常注册 | session_id="sess_001", agent_id="analyst-agent", phase="requirement", label="PRD for LOGIN" | registry 新增记录，status=SPAWNED，sessionId 匹配 |
| 001-2 | 自动时间戳 | 不传时间参数 | spawnedAt=lastActivityAt=ISO8601，且两者相等 |
| 001-3 | taskSummary 截断 | 200字以上 | 截断为前 200 字 |
| 001-4 | expected_artifacts | ["staging/specs/LOGIN_spec.md"] | expectedArtifacts 正确存储 |
| 001-5 | parent_id | "sess_old" | parentId 记录 |
| 001-6 | 全参数 | 所有字段传入 | 所有字段正确 |
| 001-7 | 重复 sessionId | 同 ID 注册两次 | 出现两条记录 |
| 001-8 | 空 registry 首次注册 | 文件不存在 | 自动创建，schema_version="1.0" |
| 001-9 | statistics 更新 | 注册 3 个 | total=3, running=3 |

### TC-004: 状态变更与查询（9 条）

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 004-1 | mark_completed | 存在的 session_id | status=COMPLETED, completedAt 设置, statistics 更新 |
| 004-2 | mark_completed 带 artifacts | ["LOGIN_spec.md"] | actualArtifacts 更新 |
| 004-3 | mark_completed 不存在 | 不存在的 ID | 返回 None，不报错 |
| 004-4 | mark_failed | 存在, failure_type=TIMEOUT | status=FAILED, failureType=TIMEOUT |
| 004-5 | mark_failed 记录 retryHistory | 存在 | retryHistory 新增记录 |
| 004-6 | get_session | 存在 | 返回完整字典 |
| 004-7 | get_session 不存在 | 不存在 | 返回 None |
| 004-8 | get_running_sessions | 3个RUNNING + 1个COMPLETED | 返回 3 条 |
| 004-9 | get_summary | 混合状态 | statistics + stuck/failed 列表正确 |

### TC-005: 重试控制（4 条）

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 005-1 | can_retry=0 | retryCount=0 | True |
| 005-2 | can_retry=1 | retryCount=1 | False |
| 005-3 | record_retry | old, new, reason | retryCount=1, status=RETRYING, retryHistory 有记录 |
| 005-4 | record_retry 不存在 | 不存在的 ID | 无变化，不报错 |

### TC-022: 属性测试（相关 4 条）

| # | 不变量 | 验证 |
|---|--------|------|
| 022-1 | retry_count ≤ MAX_RETRIES | register + record_retry 多次后验证 |
| 022-2 | 同一 sessionId 可出现多次 | 注册同 ID 2 次，有 2 条记录 |
| 022-4 | statistics 与 sessions 一致 | 增删 session 后验证 |
| 022-5 | registry 为合法 JSON | 每次写后 json.load() 不报错 |

## TDD 流程

1. 先读现有代码 `healer.py` 和 `workflow.py` 了解风格
2. **先写测试** → `tests/test_reliability/conftest.py` + `test_session_monitor.py`
3. 审视测试用例，有遗漏就补充（标注 `[SUPPLEMENT]`）
4. **再写实现** → `src/core/session_monitor.py`
5. 运行测试确保全过：
```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/test_session_monitor.py -v
```

## 产出物

| 文件 | 路径 |
|------|------|
| 源码 | `skills/project-manager/src/core/session_monitor.py` |
| 测试 fixture | `skills/project-manager/tests/test_reliability/conftest.py` |
| 测试 | `skills/project-manager/tests/test_reliability/test_session_monitor.py` |
| 追溯 | 产出 `traceability_manifest.md`（如果 `.staging` 目录存在则放那里，否则放 `docs/reliability-requirements/analysis/step1_traceability.md`） |

## 上下文参考（如需了解更多）

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§3.1 SessionMonitor）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§5.1 session_registry.json）
- 全部测试用例：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/04_test_cases.md`
