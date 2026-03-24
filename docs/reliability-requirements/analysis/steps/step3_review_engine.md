# Step 3: ReviewEngine 结构化审核引擎

## 项目背景

VRT Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发（PM/BA/SA/Dev&QA）。本次增强构建不依赖 PM 自觉性的可靠协作机制。

**核心问题**：PM 自身是 LLM，存在确认偏差（Confirmation Bias），审核子 Agent 产出时可能"睁眼说瞎话"。SKILL 定义的审核协议是软约束，PM 可以跳过。

**解决方案**：通过代码级 CLI 门禁强制执行审核。PM 调用 `openclaw pm approve` 时，CLI 内部自动执行 ReviewEngine，审核不通过直接 exit 1，PM 无法绕过。

**整体架构**：6 个 Step 逐步实现。本 Step 是第 3 步，是整个方案的**核心价值**。

## 本 Step 目标

创建 `ReviewEngine` 类，对 5 种产出物类型执行结构化审核，支持阻断/非阻断检查项。

**依赖**：Step 2 的 OutputProbe（审核前置探针）

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/core/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |
| 依赖源码 | `src/core/probe.py`（Step 2 产出） |

## 依赖模块接口摘要

```python
# 来自 Step 2: OutputProbe（你不需要实现，只需要 import 使用）
class OutputProbe:
    def probe(self, file_path) -> Tuple[bool, List[str]]: ...
    def probe_prd(self, file_path) -> Tuple[bool, List[str]]: ...
    def probe_design(self, file_path) -> Tuple[bool, List[str]]: ...
    def probe_review_report(self, file_path) -> Tuple[bool, List[str]]: ...
```

## 完整接口定义

```python
@dataclass
class CheckResult:
    """单个检查项结果"""
    check_id: str        # 如 "PRD-01"
    description: str     # 如 "包含 REQ 锚点"
    passed: bool
    is_blocking: bool    # True = 阻断项，False = 非阻断项
    message: str = ""    # 详细信息

class ReviewRecommendation(str, Enum):
    APPROVE = "APPROVE"      # 通过
    REWORK = "REWORK"        # 需要返工
    ESCALATE = "ESCALATE"    # 升级人工

@dataclass
class ReviewResult:
    """审核结果"""
    artifact_type: str          # requirements | design | src | review | test
    artifact_path: str
    session_id: str
    checks: List[CheckResult]
    passed: bool                 # True = 无阻断失败
    score: float                 # 0.0 ~ 1.0 (passed_count / total_count)
    recommendation: ReviewRecommendation
    blocking_failures: List[str] # 阻断失败项描述列表
    non_blocking_warnings: List[str]  # 非阻断警告列表
    probe_issues: List[str]      # OutputProbe 前置探针问题列表

class ReviewEngine:
    """
    结构化审核引擎。
    执行三步审核：OutputProbe 前置探针 → 结构化检查清单 → 决策规则。
    """
    
    def __init__(self, logger=None):
        self.probe = OutputProbe(logger)
        self._rework_counts: Dict[str, int] = {}
    
    def run_review(
        self,
        artifact_path: str,
        artifact_type: str,
        session_id: str,
        prd_path: str = None
    ) -> ReviewResult:
        """
        执行审核。
        
        artifact_type: "requirements" | "design" | "src" | "review" | "test"
        prd_path: 可选，PRD 文件路径（用于 src 类型时交叉验证）
        
        三步流程：
        1. OutputProbe 前置探针 → probe_issues
        2. 结构化检查清单 → checks
        3. 决策规则 → recommendation
        """
```

## 审核检查清单（完整）

### requirements（PRD — BA 产出）

| ID | 检查项 | 阻断 | 实现方式 |
|----|--------|------|---------|
| PRD-01 | 物理文件存在且路径正确 | 🚫 | `Path.exists()` |
| PRD-02 | 包含 `[REQ_[FEATURE]_xxx]` 锚点，数量 ≥ 1 | 🚫 | `re.findall(r'\[REQ_[A-Z0-9_]+_[0-9]{3,}\]', content)` |
| PRD-03 | 每个需求点有验收标准 (AC) | 🚫 | `"验收标准" in content or "AC:" in content` |
| PRD-04 | 核心章节完整（背景/目标/功能） | ⚠️ | 三者均在 content 中 |
| PRD-05 | 使用简体中文 | ⚠️ | content 长度 > 0 即通过（非严格检测） |
| PRD-06 | 文件末尾无截断标记、代码块已闭合 | 🚫 | 调用 `probe_prd()` |

### design（设计文档 — SA 产出）

| ID | 检查项 | 阻断 | 实现方式 |
|----|--------|------|---------|
| DES-01 | 物理文件存在且路径正确 | 🚫 | `Path.exists()` |
| DES-02 | 引用了 PRD 中的 REQ ID | 🚫 | 正则匹配 REQ 锚点 |
| DES-03 | 包含架构图或时序图（Mermaid） | ⚠️ | `"```mermaid" in content or "架构" in content` |
| DES-04 | 定义了接口/数据结构 | 🚫 | `"接口" in content or "API" in content or "数据结构" in content` |
| DES-05 | 增量模式：design_manifest.md 存在 | 🚫 | `Path(artifact_path).parent / "design_manifest.md" exists` |
| DES-06 | 文件末尾无截断标记 | 🚫 | 调用 `probe_design()` |

### src（源码 — Dev 产出）

| ID | 检查项 | 阻断 | 实现方式 |
|----|--------|------|---------|
| SRC-01 | 源码目录存在 | 🚫 | `Path.exists()`（检查 artifact_path 本身或其父目录） |
| SRC-02 | traceability_manifest.md 存在 | 🚫 | 在 artifact_path 同级或 .staging/ 下查找 |
| SRC-03 | 追溯差集为空（audit 通过） | 🚫 | 本 Step 中简化为：Manifest 文件存在且非空即通过（audit 逻辑复杂，后续集成时再完善） |
| SRC-04 | 存在对应的测试文件 | ⚠️ | 检查 test_ 前缀文件 |
| SRC-05 | 无硬编码密钥或敏感信息 | 🚫 | `re.search(r'(password|secret|api_key|token)\s*=\s*["\'][^"\']+["\']', content, re.I)` |

### review（评审报告 — SA CR 产出）

| ID | 检查项 | 阻断 | 实现方式 |
|----|--------|------|---------|
| CR-01 | 物理文件存在 | 🚫 | `Path.exists()` |
| CR-02 | 末尾包含 `[SA_APPROVED]` 或 `[SA_REJECTED]` | 🚫 | 精确匹配 |
| CR-03 | 若 REJECTED，明确指出问题位置 | 🚫 | 有 `[SA_REJECTED]` 且 content 中包含至少一个中文句子（长度 > 10 的中文内容） |

### test（测试报告 — QA 产出）

| ID | 检查项 | 阻断 | 实现方式 |
|----|--------|------|---------|
| QA-01 | 物理文件存在 | 🚫 | `Path.exists()` |
| QA-02 | 明确标注 PASS / FAIL 总结 | 🚫 | `"PASS" in content or "FAIL" in content` |
| QA-03 | 覆盖率数据存在 | ⚠️ | `"覆盖率" in content or "coverage" in content.lower()` |
| QA-04 | 回归测试结果包含 | 🚫 | `"回归" in content or "regression" in content.lower()` |

## 决策规则（完整）

```python
def _decide(self, session_id: str, score: float, has_blocking: bool) -> str:
    # 1. 有阻断失败
    if has_blocking or probe_issues:
        self._rework_counts[session_id] = self._rework_counts.get(session_id, 0) + 1
        
        # 连续 2 次 REWORK → 升级人工
        if self._rework_counts[session_id] >= 2:
            return ReviewRecommendation.ESCALATE
        
        return ReviewRecommendation.REWORK
    
    # 2. 评分过低
    if score < 0.6:
        self._rework_counts[session_id] = self._rework_counts.get(session_id, 0) + 1
        if self._rework_counts[session_id] >= 2:
            return ReviewRecommendation.ESCALATE
        return ReviewRecommendation.REWORK
    
    # 3. 通过 → 重置计数
    self._rework_counts.pop(session_id, None)
    return ReviewRecommendation.APPROVE
```

**关键行为**：
- ESCALATE 触发条件：同一 session_id 连续 2 次有阻断失败
- APPROVE 重置 rework_count
- **不同 session 不共享计数**

## 关键约束

1. **零外部依赖**
2. **OutputProbe 问题视为阻断**：probe_issues 直接加入 blocking_failures
3. **ESCALATE 是终态**：ESCALATE 后必须通知人工，不再自动重试
4. **rework_counts 存储在内存**：进程重启后清零（可接受，因为审核是实时操作）

## 测试用例（33 条，必须全部通过）

### TC-010: 审核决策（8 条）

| # | 用例 | 预期 |
|---|------|------|
| 010-1 | 全部通过 | APPROVE, score=1.0 |
| 010-2 | 有阻断项失败 | REWORK |
| 010-3 | 仅非阻断失败 | APPROVE（有警告） |
| 010-4 | score < 0.6 | REWORK |
| 010-5 | 连续 2 次 REWORK | ESCALATE |
| 010-6 | REWORK 后恢复 | APPROVE, count 重置 |
| 010-7 | 不同 session 不共享 | session_B 首次不 ESCALATE |
| 010-8 | 探针失败视为阻断 | blocking_failures 含探针问题 |

### TC-011: PRD 审核（6 条）

| # | 用例 | 预期 |
|---|------|------|
| 011-1 | 完整 PRD | APPROVE |
| 011-2 | 无 REQ 锚点 | REWORK |
| 011-3 | 无验收标准 | REWORK |
| 011-4 | 末尾截断 | REWORK |
| 011-5 | 全英文 | APPROVE（有警告） |
| 011-6 | 文件不存在 | REWORK |

### TC-012: 设计审核（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 012-1 | 完整设计 | APPROVE |
| 012-2 | 未引用 PRD ID | REWORK |
| 012-3 | 无接口定义 | REWORK |
| 012-4 | 缺 design_manifest | REWORK |
| 012-5 | 无 Mermaid | APPROVE（有警告） |

### TC-013: 代码审核（4 条）

| # | 用例 | 预期 |
|---|------|------|
| 013-1 | 完整代码 | APPROVE |
| 013-2 | 无 manifest | REWORK |
| 013-3 | 含硬编码密钥 | REWORK |
| 013-4 | 无测试文件 | APPROVE（有警告） |

### TC-014: 评审报告审核（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 014-1 | 含 [SA_APPROVED] | APPROVE |
| 014-2 | [SA_REJECTED] + 修复建议 | APPROVE |
| 014-3 | [SA_REJECTED] 无修复建议 | REWORK |
| 014-4 | 无签章 | REWORK |
| 014-5 | 文件不存在 | REWORK |

### TC-015: 测试报告审核（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 015-1 | PASS + 回归 | APPROVE |
| 015-2 | FAIL 总结 | APPROVE |
| 015-3 | 无 PASS/FAIL | REWORK |
| 015-4 | 无回归结果 | REWORK |
| 015-5 | 无覆盖率 | APPROVE（有警告） |

## TDD 流程

1. 确认 Step 2 的 `probe.py` 已就位（`src/core/probe.py`）
2. **先写测试** → `tests/test_reliability/test_review_engine.py`
3. 审视测试用例，补充边界情况
4. **再写实现** → `src/core/review_engine.py`
5. 运行：
```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/test_review_engine.py -v
```

## 产出物

| 文件 | 路径 |
|------|------|
| 源码 | `skills/project-manager/src/core/review_engine.py` |
| 测试 | `skills/project-manager/tests/test_reliability/test_review_engine.py` |

## 上下文参考

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§3.3 ReviewEngine, §4 CLI门禁）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§7 审核检查清单）
- Step 2 OutputProbe：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/steps/step2_output_probe.md`
- 全部测试用例：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/04_test_cases.md`（TC-010~015）
- 后续依赖：Step 4 CLI 集成将使用本模块
