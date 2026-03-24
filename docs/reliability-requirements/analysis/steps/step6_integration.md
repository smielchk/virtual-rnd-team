# Step 6: workflow_state 扩展 + 全局集成

## 项目背景

VRT Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发（PM/BA/SA/Dev&QA）。本次增强构建不依赖 PM 自觉性的可靠协作机制。

**整体架构**：6 个 Step 逐步实现。本 Step 是第 6 步，也是最后一步。

## 本 Step 目标

1. 扩展 `workflow_state.json`，增加检查点机制和 PM 状态恢复能力
2. 将所有新模块在 workflow.py 中完整集成
3. 全局集成测试，确保全量 121+ 条测试通过

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/core/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |
| 需修改的文件 | `src/core/workflow.py`（主要修改） |

## 依赖模块（Step 1~5 产出）

```python
# Step 1: SessionMonitor（session_monitor.py）
class SessionMonitor:
    def register_session(self, session_id, agent_id, phase, label, ...) -> Dict
    def poll_and_update(self, sessions_list_result) -> List[Dict]
    def detect_stuck_sessions(self) -> List[Dict]
    def mark_completed(self, session_id, artifacts=None) -> Optional[Dict]
    def mark_failed(self, session_id, failure_type, reason) -> Optional[Dict]
    def get_session(self, session_id) -> Optional[Dict]
    def get_running_sessions(self) -> List[Dict]
    def get_summary(self) -> Dict
    def can_retry(self, session_id) -> bool
    def record_retry(self, old_session_id, new_session_id, reason) -> None

# Step 2: OutputProbe（probe.py）
class OutputProbe:
    def probe(self, file_path) -> Tuple[bool, List[str]]
    def probe_prd(self, file_path) -> Tuple[bool, List[str]]
    def probe_design(self, file_path) -> Tuple[bool, List[str]]
    def probe_review_report(self, file_path) -> Tuple[bool, List[str]]
    def probe_code(self, file_path) -> Tuple[bool, List[str]]

# Step 3: ReviewEngine（review_engine.py）
class ReviewEngine:
    def run_review(self, artifact_path, artifact_type, session_id, prd_path=None) -> ReviewResult

# Step 5: RetryDispatcher（retry_dispatcher.py）
class RetryDispatcher:
    def classify_failure(self, output=None, session_id=None) -> str
    def should_retry(self, session_id) -> Tuple[bool, str]
    def prepare_retry(self, session_id, original_task, output=None) -> RetryDecision
    def build_human_notification(self, session_id, project_name) -> str
```

## workflow_state.json 扩展（完整 Schema）

### 现有字段（保持不变）

```json
{
  "project_id": "AgentEngine-dev",
  "project_mode": "standard | incremental",
  "version": "3.9.0+",
  "artifacts": {
    "requirements": { "status": "pending | in_progress | approved", "files": [...], "fingerprint": "sha256..." },
    ...
  },
  "approval_history": [...]
}
```

### 新增字段

```json
{
  "current_phase": "requirement | design | dev | test | promote | null",
  "current_session_id": "string | null",
  "checkpoints": [
    {
      "phase": "requirement",
      "status": "APPROVED | REJECTED | SKIPPED",
      "approvedAt": "ISO8601 UTC | null",
      "artifacts": ["specs/LOGIN_spec.md"],
      "sessionId": "sess_abc123 | null",
      "reviewScore": 0.95,
      "reviewRecommendation": "APPROVE"
    }
  ]
}
```

### 新增字段说明

| 字段 | 类型 | 用途 | 写入时机 |
|------|------|------|---------|
| current_phase | string | PM 当前所在的研发阶段 | 每次 phase 切换时 |
| current_session_id | string/null | PM 正在等待的子 session | sessions_spawn 成功后 |
| checkpoints | array | 阶段完成记录 | approve 通过后 |
| checkpoints[].phase | string | 阶段名 | - |
| checkpoints[].status | enum | APPROVED/REJECTED/SKIPPED | - |
| checkpoints[].approvedAt | ISO8601/null | 审批时间 | - |
| checkpoints[].artifacts | array | 该阶段的产出文件 | - |
| checkpoints[].sessionId | string/null | 执行该阶段的 session | - |
| checkpoints[].reviewScore | float/null | 审核得分 | - |
| checkpoints[].reviewRecommendation | string/null | 审核建议 | - |

## 集成到 workflow.py（完整规格）

### 6.1 __init__ 新增初始化

```python
class WorkflowManager:
    def __init__(self, project_dir, ...):
        # ... 现有初始化 ...
        
        # 新增模块初始化
        from core.session_monitor import SessionMonitor
        from core.review_engine import ReviewEngine
        from core.retry_dispatcher import RetryDispatcher
        
        self.session_monitor = SessionMonitor(self.project_staging_dir, self.logger)
        self.review_engine = ReviewEngine(self.logger)
        self.retry_dispatcher = RetryDispatcher(self.session_monitor, self.logger)
```

### 6.2 状态恢复方法

```python
def get_current_state(self) -> Dict:
    """
    读取 workflow_state.json，返回当前状态。
    
    Returns:
    {
        "current_phase": "requirement",
        "current_session_id": "sess_xxx",
        "last_checkpoint": { ... 最新的 checkpoint },
        "all_checkpoints": [ ... ]
    }
    如果 state 文件不存在或无新增字段，返回合理的默认值。
    """

def recover_state(self) -> Dict:
    """
    恢复中断的流程。
    
    流程：
    1. 读取 workflow_state.json
    2. 如果 current_session_id 非空 → 检查该 session 是否仍在运行
       a. 运行中 → 返回 "继续等待: session_id"
       b. 已完成 → 返回 "session 已完成，可进入下一阶段"
       c. 已失败/卡死 → 返回建议 "可重试/需要人工介入"
    3. 如果 current_phase 非空 → 返回 "从 {phase} 阶段恢复"
    4. 如果有 checkpoints → 返回最近完成的阶段
    
    Returns:
    {
        "action": "CONTINUE_WAITING | PROCEED_NEXT | RETRY_AVAILABLE | MANUAL_INTERVENTION | START_FRESH",
        "phase": "string",
        "session_id": "string | null",
        "detail": "string (人类可读的恢复建议)"
    }
    """
```

### 6.3 阶段推进时写入检查点

```python
def advance_phase(self, new_phase: str, session_id: str = None, 
                  artifacts: List[str] = None, review_result = None):
    """
    推进到下一阶段。
    
    在现有 approve 逻辑成功后调用：
    1. current_phase = new_phase
    2. current_session_id = session_id
    3. 如果有 review_result → 写入 checkpoint（含 reviewScore 等）
    4. 如果 artifacts → 记录到 checkpoint
    5. 更新 workflow_state.json
    """
```

## 集成测试场景（完整）

### 场景 1：完整流程

```
1. register_session(phase=requirement)
2. mark_completed(session_id, artifacts=[LOGIN_spec.md])
3. run_review(artifact=LOGIN_spec.md, type=requirements) → APPROVE
4. advance_phase(design)
5. get_current_state() → current_phase=design
```

### 场景 2：审核门禁

```
1. register_session(phase=requirement)
2. mark_completed(session_id, artifacts=[incomplete_spec.md])
3. run_review(artifact=incomplete_spec.md, type=requirements) → REWORK
4. approve 应被 CLI 拒绝（exit 1）
```

### 场景 3：状态恢复

```
1. 正常推进到 design 阶段
2. 模拟中断（重新创建 WorkflowManager）
3. get_current_state() → current_phase=design
4. recover_state() → action=START_FRESH（session 已丢失）
```

### 场景 4：重试流程

```
1. register_session → mark_failed(TIMEOUT)
2. classify_failure() → TIMEOUT
3. should_retry() → True
4. prepare_retry() → enhanced_task
5. record_retry() → 新 session
6. mark_completed(新 session)
7. should_retry() → False（已用完）
```

### 场景 5：STUCK 检测 + 人工通知

```
1. register_session → 等待 11min
2. detect_stuck_sessions() → 标记 STUCK
3. should_retry() → True
4. 重试 → 再次 STUCK
5. should_retry() → False
6. build_human_notification() → 完整通知
```

## 关键约束

1. **向后兼容**：现有 workflow_state.json 无新增字段时， WorkflowManager 正常工作（默认值）
2. **checkpoint 只增不改**：一旦写入不修改历史
3. **current_phase 是单值**：同一时间只有一个阶段
4. **session_id 与 phase 绑定**：current_session_id 是当前 phase 的执行者

## 测试用例

### TC-021: workflow_state 扩展（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 021-1 | 写入 current_phase | 正确存储 |
| 021-2 | 写入 current_session_id | 正确存储 |
| 021-3 | 写入 checkpoint | 含 phase/status/approvedAt/artifacts/sessionId |
| 021-4 | 多个 checkpoint | 按顺序，2 条 |
| 021-5 | 读取恢复 | 正确解析 |

### TC-022: 属性测试（全 6 条）

| # | 不变量 |
|---|--------|
| 022-1 | retry_count ≤ MAX_RETRIES |
| 022-2 | 同一 sessionId 可出现多次 |
| 022-3 | ReviewResult.score ∈ [0.0, 1.0] |
| 022-4 | statistics 与 sessions 一致 |
| 022-5 | registry 为合法 JSON |
| 022-6 | CLI exit code 与 passed 一致 |

### 集成测试（新增）

| 场景 | 验证 |
|------|------|
| 完整流程 | spawn → complete → review → approve → advance |
| 审核门禁 | 不完整产出 → approve 被拒 |
| 状态恢复 | 中断后读 state 恢复阶段 |
| 重试流程 | fail → classify → retry → complete |
| STUCK + 通知 | stuck → retry → stuck → 人工通知 |

## 最终验收标准

```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/ -v
# 预期：全部通过（121+ 条）
```

## 产出物

| 文件 | 操作 |
|------|------|
| `src/core/workflow.py` | 扩展 state schema + 集成所有模块 |
| `tests/test_reliability/test_integration.py` | 新建全局集成测试 |
| `tests/test_reliability/test_workflow_state.py` | 新建 TC-021 测试 |

## 代码质量清理（Step 2 审核遗留）

以下问题在 Step 2 审核时发现，不影响功能，统一在 Step 6 集成时修复：

### 1. 导入风格统一
- **问题**：probe.py 测试用 `from src.core.probe import OutputProbe`，与 session_monitor 的 `sys.path + from core.xxx` 不一致
- **修复**：所有测试文件统一为 `sys.path + from core.xxx` 风格
- **涉及文件**：`tests/test_reliability/test_probe.py`

### 2. 重复文件读取
- **问题**：probe.py 的领域探针（probe_prd/probe_design/probe_review_report/probe_code）先调 `probe()` 读取文件，然后自己又 `path.read_text()` 重复读取
- **修复**：新增内部方法 `_probe_with_content()` 返回 `(is_complete, issues, content)`，领域探针直接调用
- **涉及文件**：`src/core/probe.py`

## 上下文参考

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§5 集成架构）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§4 状态恢复, §9 集成测试）
- Step 1~5 文档：`steps/step1~5_*.md`
- 全部测试用例：`04_test_cases.md`（TC-021, TC-022）
