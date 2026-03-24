# 架构设计: Agent 可靠协作机制

> VRT Skills 工程可靠性增强 — 技术架构
> 
> 版本：v1.0 | 日期：2026-03-18

---

## 1. 现有架构概述

### 1.1 当前组件

```
┌─────────────────────────────────────────────────────────┐
│                     PM Agent (LLM)                       │
│  ┌───────────────────────────────────────────────────┐  │
│  │             project-manager SKILL.md                │  │
│  │  (协议定义 — 软约束，依赖 PM 自觉遵守)              │  │
│  └───────────────────────────────────────────────────┘  │
│                         │                                │
│  ┌──────────────────────┼──────────────────────────┐    │
│  │              sessions_spawn                       │    │
│  │              sessions_list                        │    │
│  │              exec / read / write                  │    │
│  └──────────┬───────────┼───────────┬──────────────┘    │
│             │           │           │                    │
│             ▼           ▼           ▼                    │
│         BA Agent     SA Agent    Dev/QA Agent           │
│                                                        │
│  ┌──────────────────────────────────────────────────┐  │
│  │        WorkflowManager (workflow.py)               │  │
│  │  - workflow_state.json                             │  │
│  │  - approval_history.json                           │  │
│  │  - sha256 指纹校验                                 │  │
│  │  - audit.py (需求 ID 追溯)                         │  │
│  │  - healer.py (环境自愈)                            │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### 1.2 核心问题

PM SKILL.md 是**唯一的可靠性保障层**，它是协议（文本描述），不是代码（硬约束）。PM 可以通过 `sessions_spawn`、`exec` 等工具违反任何 SKILL 规则。

---

## 2. 目标架构

### 2.1 架构原则

1. **硬约束优于软协议**：关键路径上的校验由 Python 代码执行，而非 LLM 自觉
2. **状态外置化**：所有关键状态持久化到物理文件
3. **模块化**：新模块以组合方式集成，不修改现有核心逻辑
4. **渐进式**：每个模块可独立交付，不依赖其他新模块

### 2.2 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        PM Agent (LLM)                           │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                project-manager SKILL.md                    │   │
│  │  (协议定义 + 状态恢复协议 + 重派发协议)                    │   │
│  └──────────────────────────────────────────────────────────┘   │
│                             │                                    │
│  ┌──────────────────────────┼──────────────────────────────┐    │
│  │        CLI 门禁层 (新增)                                  │    │
│  │                                                           │    │
│  │  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │    │
│  │  │ pm review   │  │ pm approve   │  │ pm check       │  │    │
│  │  │ (自动审核)   │  │ (审核门禁)   │  │ (防跳步门禁)   │  │    │
│  │  └──────┬──────┘  └──────┬───────┘  └───────┬────────┘  │    │
│  │         │                │                   │           │    │
│  │         ▼                ▼                   ▼           │    │
│  │  ┌──────────────────────────────────────────────────┐    │    │
│  │  │              ReviewEngine (新增)                   │    │    │
│  │  │  ┌──────────────┐  ┌──────────────────────────┐  │    │    │
│  │  │  │ OutputProbe  │  │ 结构化检查清单            │  │    │    │
│  │  │  │ (完整性探针) │  │ (阻断/非阻断分级)        │  │    │    │
│  │  │  └──────────────┘  └──────────────────────────┘  │    │    │
│  │  └──────────────────────────────────────────────────┘    │    │
│  └──────────────────────────────────────────────────────────┘   │
│                             │                                    │
│  ┌──────────────────────────┼──────────────────────────────┐    │
│  │        状态管理层 (新增)                                  │    │
│  │                                                           │    │
│  │  ┌──────────────────────────────────────────────────┐    │    │
│  │  │           SessionMonitor (新增)                     │    │    │
│  │  │  - session_registry.json CRUD                     │    │    │
│  │  │  - detect_stuck_sessions()                        │    │    │
│  │  │  - poll_and_update() → SessionEvent[]             │    │    │
│  │  └──────────────────────────────────────────────────┘    │    │
│  │                                                           │    │
│  │  ┌──────────────────────────────────────────────────┐    │    │
│  │  │           RetryDispatcher (新增)                    │    │    │
│  │  │  - classify_failure() → FailureType               │    │    │
│  │  │  - prepare_retry() → RetryDecision                │    │    │
│  │  │  - build_human_notification()                     │    │    │
│  │  └──────────────────────────────────────────────────┘    │    │
│  └──────────────────────────────────────────────────────────┘   │
│                             │                                    │
│  ┌──────────────────────────┼──────────────────────────────┐    │
│  │        已有层 (保持不变)                                 │    │
│  │  ┌──────────────────────────────────────────────────┐    │    │
│  │  │        WorkflowManager (workflow.py)               │    │    │
│  │  │  - workflow_state.json (扩展)                      │    │    │
│  │  │  - approval_history.json                           │    │    │
│  │  │  - AuditEngine (audit.py)                          │    │    │
│  │  │  - SelfHealer (healer.py)                          │    │    │
│  │  └──────────────────────────────────────────────────┘    │    │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              持久化存储                                    │   │
│  │  ┌──────────────────┐  ┌───────────────────────────┐    │   │
│  │  │ session_registry  │  │ workflow_state.json       │    │   │
│  │  │ .json (新增)      │  │ (扩展 checkpoints 等)     │    │   │
│  │  └──────────────────┘  └───────────────────────────┘    │   │
│  │  ┌──────────────────┐  ┌───────────────────────────┐    │   │
│  │  │ pm_audit_log     │  │ approval_history.json     │    │   │
│  │  │ .json (新增)      │  │ (已有)                    │    │   │
│  │  └──────────────────┘  └───────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 模块设计

### 3.1 SessionMonitor — 会话生命周期监控器

**文件**：`skills/project-manager/src/core/session_monitor.py`
**迭代**：Iter-1/2
**职责**：Session 注册、轮询更新、STUCK 检测、状态持久化

#### 接口设计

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

@dataclass
class SessionEvent:
    """状态变更事件"""
    event_type: SessionEventType  # COMPLETED | FAILED | STUCK
    session_id: str
    agent_id: str
    label: str
    reason: Optional[str] = None

class SessionMonitor:
    def __init__(self, project_staging_dir: Path, logger=None): ...
    
    # ── 写入 ──
    def register_session(self, session_id, agent_id, phase, label,
                         task_summary="", expected_artifacts=None, 
                         parent_id=None) -> Dict
    """sessions_spawn 成功后调用，写入注册表"""
    
    # ── 轮询 ──
    def poll_and_update(self, sessions_list_result: List[Dict]) -> List[SessionEvent]
    """轮询后更新状态，返回状态变更事件列表"""
    
    # ── 检测 ──
    def detect_stuck_sessions(self) -> List[Dict]
    """检测并标记 STUCK 的 session（按角色差异化阈值）"""
    
    # ── 状态变更 ──
    def mark_completed(self, session_id, artifacts=None) -> Optional[Dict]
    def mark_failed(self, session_id, failure_type, reason) -> Optional[Dict]
    
    # ── 查询 ──
    def get_session(self, session_id) -> Optional[Dict]
    def get_running_sessions(self) -> List[Dict]
    def get_summary(self) -> Dict
    
    # ── 重试 ──
    def can_retry(self, session_id) -> bool
    def record_retry(self, old_session_id, new_session_id, reason) -> None
```

#### 按角色差异化超时阈值

```python
STUCK_THRESHOLDS = {
    "analyst-agent":   10 * 60,   # BA: 10 分钟
    "architect-agent": 20 * 60,   # SA: 20 分钟
    "devops-agent":    40 * 60,   # Dev/QA: 40 分钟
    "_default":        30 * 60,   # 默认: 30 分钟
}
```

#### STUCK 检测流程

```
1. 读取 session_registry.json
2. 遍历 status = RUNNING/SPAWNED 的 session
3. 对每个 session：
   a. 根据 agentId 获取超时阈值
   b. 计算 idle_seconds = now - lastActivityAt
   c. IF idle_seconds > threshold:
      - 设置 status = STUCK
      - 设置 failureType = TIMEOUT
      - 记录 idle 时长
4. 写回 session_registry.json
5. 返回被标记为 STUCK 的 session 列表
```

### 3.2 OutputProbe — 产出完整性探针

**文件**：`skills/project-manager/src/core/probe.py`
**迭代**：Iter-3
**职责**：检测产出物是否完整（非截断）

#### 接口设计

```python
class OutputProbe:
    TRUNCATION_MARKERS = [
        "[TRUNCATED]", "... [输出被截断]", "... [截断]",
        "Output truncated", "响应被截断",
    ]
    MIN_FILE_SIZE = 200  # 字节
    
    def __init__(self, logger=None): ...
    
    # ── 通用探针 ──
    def probe(self, file_path: str) -> Tuple[bool, List[str]]
    """
    通用完整性检测：
    - 文件存在性
    - 文件大小（< 200B 可能截断）
    - 代码块闭合（``` 数量为偶数）
    - 截断标记（末尾 100 字符内）
    - 未闭合 Markdown 元素
    
    Returns: (is_complete, issues)
    """
    
    # ── 领域探针 ──
    def probe_prd(self, file_path: str) -> Tuple[bool, List[str]]
    """PRD 专用：+ REQ 锚点检查 + 核心章节检查"""
    
    def probe_design(self, file_path: str) -> Tuple[bool, List[str]]
    """设计文档专用：+ Mermaid 闭合 + API/接口章节"""
    
    def probe_review_report(self, file_path: str) -> Tuple[bool, List[str]]
    """评审报告专用：+ SA 物理签章检查"""
    
    def probe_code(self, file_path: str) -> Tuple[bool, List[str]]
    """代码目录专用：+ 敏感信息检测"""
```

### 3.3 ReviewEngine — 结构化审核引擎

**文件**：`skills/project-manager/src/core/review_engine.py`
**迭代**：Iter-3
**职责**：对产出物执行结构化审核，支持阻断/非阻断检查项

#### 接口设计

```python
@dataclass
class CheckResult:
    check_id: str
    description: str
    passed: bool
    is_blocking: bool
    message: str = ""

class ReviewRecommendation(str, Enum):
    APPROVE = "APPROVE"
    REWORK = "REWORK"
    ESCALATE = "ESCALATE"

@dataclass
class ReviewResult:
    artifact_type: str
    artifact_path: str
    session_id: str
    checks: List[CheckResult]
    passed: bool
    score: float           # 0.0 ~ 1.0
    recommendation: ReviewRecommendation
    blocking_failures: List[str]
    non_blocking_warnings: List[str]
    probe_issues: List[str]

class ReviewEngine:
    def __init__(self, logger=None):
        self.probe = OutputProbe(logger)
        self._rework_counts: Dict[str, int] = {}
    
    def run_review(self, artifact_path: str, artifact_type: str,
                   session_id: str, prd_path: str = None) -> ReviewResult
    """
    执行审核（三步）：
    1. OutputProbe 前置探针
    2. 结构化检查清单
    3. 决策规则
    
    artifact_type: requirements | design | src | review | test
    """
```

#### 审核决策规则

```
FOR each check IN checklist:
    IF check.is_blocking AND NOT check.passed:
        blocking_failures.append(check)
    ELIF NOT check.passed:
        non_blocking_warnings.append(check)

# 探针失败也视为阻断
IF probe_issues: blocking_failures.extend(probe_issues)

# 决策
IF blocking_failures is not empty:
    _rework_counts[session_id] += 1
    IF _rework_counts[session_id] >= 2:
        recommendation = ESCALATE    # 连续 2 次 REWORK → 升级人工
    ELSE:
        recommendation = REWORK
ELSE IF score < 0.6:
    recommendation = REWORK
ELSE:
    recommendation = APPROVE
    _rework_counts[session_id] = 0   # 重置计数
```

### 3.4 RetryDispatcher — 失败重派调度器

**文件**：`skills/project-manager/src/core/retry_dispatcher.py`
**迭代**：Iter-4
**职责**：失败分类、重派决策、人工通知

#### 接口设计

```python
class RetryDecision:
    should_retry: bool
    backoff_seconds: int
    enhanced_task: str    # 增强后的任务指令
    reason: str

class RetryDispatcher:
    BACKOFF_STRATEGY = [60]     # 只重试 1 次，退避 60s
    MAX_RETRIES = 1
    TRUNCATION_MARKERS = [...]
    RATE_LIMIT_PATTERNS = [r"rate.?limit", r"429", ...]
    
    def __init__(self, session_monitor: SessionMonitor, logger=None): ...
    
    def classify_failure(self, output=None, session_id=None) -> FailureType
    """分类失败原因"""
    
    def should_retry(self, session_id: str) -> Tuple[bool, str]
    """判断是否应该重试"""
    
    def prepare_retry(self, session_id: str, original_task: str,
                      output: str = None) -> RetryDecision
    """准备重派"""
    
    def build_human_notification(self, session_id: str,
                                  project_name: str) -> str
    """构建人工介入通知"""
```

#### 失败分类逻辑

```python
def classify_failure(self, output, session_id):
    # 1. 检查已有 failureType
    IF session has failureType: return it
    
    # 2. API 限流检测
    IF output contains "rate limit" / "429" / "too many requests":
        return API_RATE_LIMIT
    
    # 3. 截断检测
    IF output ends with truncation marker:
        return TRUNCATED
    IF output has odd number of "```":
        return TRUNCATED
    IF len(output.strip()) < 200:
        return TRUNCATED
    
    # 4. 默认
    return TIMEOUT
```

---

## 4. CLI 门禁集成

### 4.1 核心设计：approve 内嵌审核

```
┌─────────────────────────────────────────────┐
│ PM: openclaw pm approve --repo xxx --phase requirement  │
│                         │                              │
│                         ▼                              │
│              ┌──────────────────┐                      │
│              │  1. 检查前置阶段  │ ← check_phases()    │
│              │     是否已完成    │                      │
│              └────────┬─────────┘                      │
│                  pass │ fail → exit 1                  │
│                       ▼                                │
│              ┌──────────────────┐                      │
│              │  2. 定位产出物    │                      │
│              │  (phase→路径映射) │                      │
│              └────────┬─────────┘                      │
│                       ▼                                │
│              ┌──────────────────┐                      │
│              │  3. 执行审核      │ ← ReviewEngine      │
│              │  (probe+checklist)│   + OutputProbe      │
│              └────────┬─────────┘                      │
│                 pass │ fail → exit 1                   │
│                      │    (输出失败项)                  │
│                      ▼                                 │
│              ┌──────────────────┐                      │
│              │  4. 原有 approve  │ ← 现有逻辑          │
│              │     逻辑         │                      │
│              └────────┬─────────┘                      │
│                       ▼                                │
│                   exit 0                                │
└─────────────────────────────────────────────┘
```

**关键点**：PM 无法绕过步骤 3。即使 PM 想直接 approve，CLI 也会先执行审核。

### 4.2 workflow.py 集成点

```python
# main.py 新增 review 子命令
@cli.command()
def review(repo, artifact, type):
    """对产出物执行自动审核"""
    engine = ReviewEngine(logger)
    result = engine.run_review(artifact, type, session_id="manual")
    
    if not result.passed:
        print(f"🚨 Review FAILED [{result.recommendation}]")
        for f in result.blocking_failures:
            print(f"  - {f}")
        sys.exit(1)
    
    print(f"✅ Review PASSED (score={result.score:.2f})")
    if result.non_blocking_warnings:
        for w in result.non_blocking_warnings:
            print(f"  ⚠️ {w}")
    sys.exit(0)

# 现有 approve 命令修改
@cli.command()
def approve(repo, phase):
    # --- 新增：自动审核 ---
    artifacts = get_phase_artifacts(repo, phase)  # phase → artifact 路径映射
    for art_path, art_type in artifacts:
        engine = ReviewEngine(logger)
        result = engine.run_review(art_path, art_type, session_id="auto")
        if not result.passed:
            print(f"🚨 审核失败 [{art_type}] {art_path}")
            for f in result.blocking_failures:
                print(f"  - {f}")
            sys.exit(1)
    
    # --- 原有 approve 逻辑 ---
    workflow.approve_artifact(...)
```

---

## 5. 状态流转

### 5.1 子任务状态机

```
                    sessions_spawn
                         │
                         ▼
                    ┌─────────┐
          ┌────────│ SPAWNED │────────┐
          │        └────┬────┘        │
          │             │ 首次活动     │
          │             ▼             │
          │       ┌─────────┐         │
          │       │ RUNNING │─────────┤
          │       └────┬────┘         │
          │            │              │
          │     ┌──────┼──────┐       │
          │     │      │      │       │
          │     ▼      ▼      ▼       │
          │  ┌──────┐┌──────┐┌──────┐│
          │  │COMPL.││STUCK ││FAILED││
          │  └──┬───┘└──┬───┘└──┬───┘│
          │     │       │       │    │
          │     ▼       ▼       ▼    │
          │   审核通过  can_retry?  can_retry?
          │     │     YES│  NO │   YES│  NO │
          │     ▼        ▼      │    ▼      │
          │  流转下一   RETRYING  │  CANCELLED
          │  阶段       │        │  (逻辑取消)
          │             ▼        ▼
          │          新session  通知人类
          │          RUNNING    + FAILED
          │
          │ (审核不通过)
          └─────► REWORK ──► 重派发
                        │
                   连续 2 次
                        │
                        ▼
                    ESCALATE
                   (通知人类)
```

### 5.2 项目阶段流转（带门禁）

```
  requirement ──► design ──► dev ──► test ──► promote
       │            │         │        │         │
       │ check      │ check   │ check  │ check   │ check
       │ 前置阶段   │ 前置    │ 前置   │ 前置    │ 全部完成
       │            │         │        │         │
       ▼            ▼         ▼        ▼         ▼
  [human       [human    [human  [human     [human
   approve]     approve]  approve] approve]  approve]
       │            │         │        │         │
       ▼            ▼         ▼        ▼         ▼
  [review      [review   [SA CR  [QA      [atomic
   engine]     engine]   review] verify]  promote]
       │            │         │        │         │
       ▼            ▼         ▼        ▼         ▼
  checkpoint   checkpoint checkpoint checkpoint  release
```

---

## 6. 降级策略

当 OpenClaw 平台能力不足时：

| 场景 | 正常模式 | 降级模式 | 影响 |
|------|---------|---------|------|
| 无 `sessions_list` | PM 每 2min 主动轮询 | 子 agent 通过消息回执通知 PM；审核门禁仍正常 | STUCK 自动检测失效，但基本流程不受影响 |
| 无 `sessions_cancel` | PM 取消卡死的 session | 标记 STUCK 后逻辑取消，不再等待 | 子 agent 可能继续消耗资源 |
| 无 session 状态推送 | 实时状态同步 | PM 在收到人类消息时顺便检查状态 | 状态更新延迟增大 |
| `sessions_list` 返回字段不全 | 依赖 lastActivityAt 判定 STUCK | 退化为仅检查文件最后修改时间 | STUCK 检测精度降低 |

**降级原则**：降级模式**不影响** CLI 门禁（review/approve/check）的执行。审核和门禁是代码级的，不依赖平台能力。

---

## 7. 测试策略

### 7.1 单元测试

| 模块 | 测试方法 | 验证内容 |
|------|---------|---------|
| SessionMonitor | `test_register_session` | 写入 registry 后字段正确 |
| SessionMonitor | `test_detect_stuck` | mock 时间，验证按角色差异化超时 |
| SessionMonitor | `test_poll_and_update` | 平台状态变化正确映射到 registry |
| SessionMonitor | `test_can_retry` | retry_count >= 1 时返回 False |
| OutputProbe | `test_probe_truncation` | 未闭合代码块、截断标记被检测 |
| OutputProbe | `test_probe_prd` | 缺少 REQ 锚点被检测 |
| ReviewEngine | `test_blocking_failure` | 阻断项失败 → REWORK |
| ReviewEngine | `test_escalate` | 连续 2 次 REWORK → ESCALATE |
| ReviewEngine | `test_score_calculation` | score 在 [0.0, 1.0] |
| RetryDispatcher | `test_classify_failure` | 4 种失败类型正确分类 |
| RetryDispatcher | `test_max_retries` | 超过 1 次不再重试 |

### 7.2 集成测试

| 场景 | 验证内容 |
|------|---------|
| 完整流程 | spawn → poll → COMPLETED → review → approve → 下一阶段 |
| 超时检测 | spawn → 模拟时间流逝 → STUCK → retry → COMPLETED |
| 审核门禁 | 不完整 PRD → approve 被 CLI 拒绝（exit 1） |
| 重试上限 | 2 次失败 → 第 3 次触发人工通知 |
| 降级模式 | 无 sessions_list 时审核仍正常执行 |
| 状态恢复 | PM 中断后读取 workflow_state.json 恢复正确阶段 |

### 7.3 属性测试（不变量）

- `retry_count` 永远 ≤ `MAX_RETRIES`（1）
- `session_registry.json` 中同一 `sessionId` 不重复
- `ReviewResult.score` 始终在 `[0.0, 1.0]`
- CLI exit code 与 ReviewResult.passed 一致

---

## 8. 文件清单

### 新增文件

| 文件路径 | 模块 | 迭代 |
|---------|------|------|
| `skills/project-manager/src/core/session_monitor.py` | SessionMonitor | Iter-1/2 |
| `skills/project-manager/src/core/probe.py` | OutputProbe | Iter-3 |
| `skills/project-manager/src/core/review_engine.py` | ReviewEngine | Iter-3 |
| `skills/project-manager/src/core/retry_dispatcher.py` | RetryDispatcher | Iter-4 |
| `.staging/session_registry.json` | 运行时生成 | Iter-1 |
| `.staging/pm_audit_log.json` | 运行时生成 | Iter-5 |

### 修改文件

| 文件路径 | 修改内容 | 迭代 |
|---------|---------|------|
| `skills/project-manager/src/main.py` | 新增 review/status 子命令；approve 内嵌审核 | Iter-1/3 |
| `skills/project-manager/src/core/workflow.py` | `__init__` 初始化 SessionMonitor/ReviewEngine | Iter-1/3 |
| `skills/project-manager/SKILL.md` | 新增 §2.1.2 审核清单、§2.9 重派发协议、状态恢复协议 | 各迭代 |

---

## 9. 风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|---------|
| PM 不调用 CLI 直接 approve | 高 | 高 | 无法完全消除；在 SKILL 中强化 + 人类审查 |
| sessions_list 字段不全 | 中 | 中 | 降级模式；优先使用消息回执 |
| 审核误判（假阳性） | 低 | 中 | 非阻断项仅警告不阻断；ESCALATE 机制 |
| 文件锁竞争 | 低 | 中 | 沿用 fcntl 模式；读写分离（LOCK_SH/LOCK_EX） |
| 多项目 session_registry 膨胀 | 低 | 低 | 定期归档 COMPLETED 状态的旧 session |

---

_版本: v1.0 | 作者: 天清 🐘 | 日期: 2026-03-18_
