# Step 4: CLI 集成 — review / approve / status

## 项目背景

VRT Skills 工程基于 OpenClaw 平台实现多 Agent 协作研发（PM/BA/SA/Dev&QA）。本次增强构建不依赖 PM 自觉性的可靠协作机制。

**核心设计**：将审核从"PM 自觉行为"变为"CLI 门禁硬约束"。`openclaw pm approve` 内嵌 ReviewEngine，审核不通过直接 exit 1。

**整体架构**：6 个 Step 逐步实现。本 Step 是第 4 步，将前 3 步的模块通过 CLI 暴露给 PM 使用。

## 本 Step 目标

实现 3 个 CLI 命令 + 集成到 workflow.py：
1. `openclaw pm status` — 查看子任务健康状态
2. `openclaw pm review` — 对产出物执行自动审核
3. `openclaw pm approve` — **修改现有命令**，内嵌审核门禁

## 工作目录

| 路径 | 说明 |
|------|------|
| `VRT_WORKSPACE_ROOT` | `/home/ubuntu/virtual-rnd-team` |
| 源码目录 | `skills/project-manager/src/` |
| 测试目录 | `skills/project-manager/tests/test_reliability/` |
| 需修改的文件 | `src/main.py`, `src/core/workflow.py` |

## 依赖模块接口摘要

```python
# 来自 Step 1: SessionMonitor
class SessionMonitor:
    def __init__(self, project_staging_dir: Path, logger=None): ...
    def get_summary(self) -> Dict:
        """返回 {statistics, stuck_sessions, failed_sessions}"""

# 来自 Step 3: ReviewEngine
class ReviewEngine:
    def __init__(self, logger=None): ...
    def run_review(self, artifact_path, artifact_type, session_id, prd_path=None) -> ReviewResult:
        """返回 ReviewResult 对象"""
        # ReviewResult.passed: bool
        # ReviewResult.score: float
        # ReviewResult.recommendation: APPROVE | REWORK | ESCALATE
        # ReviewResult.blocking_failures: List[str]
        # ReviewResult.non_blocking_warnings: List[str]
```

## 现有代码结构（修改前必须了解）

### main.py 现有命令结构

```python
# /home/ubuntu/virtual-rnd-team/skills/project-manager/src/main.py
# 现有子命令：init, audit, approve, check, promote, status（status 已存在但未实现）
# 使用 argparse 或 click（请先读取确认）
```

### workflow.py 现有结构

```python
# /home/ubuntu/virtual-rnd-team/skills/project-manager/src/core/workflow.py
class WorkflowManager:
    def __init__(self, project_dir, ...):
        # 初始化，管理 workflow_state.json 等
    
    def approve_artifact(self, file_name, reviewer):
        # 现有 approve 逻辑
```

**⚠️ 必须先读取这两个文件了解现有结构，不要凭猜测修改！**

## CLI 命令完整规格

### 4.1 `openclaw pm status`

```
用法: openclaw pm status --repo [NAME] [--json]
功能: 显示项目子任务健康状态

行为:
1. 读取 ${VRT_WORKSPACE_ROOT}/projects/${NAME}/.staging/session_registry.json
2. 如果文件不存在，显示 "总任务: 0"
3. 如果 --json，输出 JSON 格式
4. 否则输出人类可读格式

输出格式（人类可读）:
📊 项目健康状态: {NAME}
   总任务: {total}    运行中: {running}    已完成: {completed}    卡死: {stuck}    失败: {failed}

⚠️ 卡死任务:
   - [{agentId}] {label} (idle={X}min)

❌ 失败任务:
   - {label}: {lastError}

Exit Code: 0 (成功) | 1 (项目不存在)
```

### 4.2 `openclaw pm review`

```
用法: openclaw pm review --repo [NAME] --artifact [PATH] --type [TYPE]
功能: 对指定产出物执行自动审核

TYPE: requirements | design | src | review | test

行为:
1. 创建 ReviewEngine 实例
2. 调用 run_review(artifact_path, type, session_id="manual")
3. 输出结果

输出格式（通过）:
✅ Review PASSED [{type}] - score: {score}
⚠️ Warnings: {warnings 列表}

输出格式（不通过）:
🚨 Review FAILED [{type}] - score: {score}
Blocking Failures:
  - {失败项 1}
  - {失败项 2}

Exit Code: 0 (通过) | 1 (不通过) | 2 (文件不存在/参数错误)
```

### 4.3 `openclaw pm approve`（修改现有）

```
用法: openclaw pm approve --repo [NAME] --phase [PHASE]（现有参数保持不变）
修改: 在现有 approve 逻辑前，自动执行 ReviewEngine 检查

新增流程:
1. 定位产出物（phase → artifact 路径映射，见下方）
2. 对每个产出物执行 ReviewEngine 审核
3. 审核不通过 → 输出失败项 → exit 1（approve 不执行）
4. 审核通过 → 执行原有 approve 逻辑

phase → artifact 映射:
  requirement → .staging/specs/*_spec.md → type=requirements
  design      → .staging/design/*_design.md → type=design
  dev         → .staging/src/ + .staging/traceability_manifest.md → type=src
  test        → .staging/tests/ 或测试报告文件 → type=test
```

## 集成点代码

### 4.4 main.py 修改要点

```python
# 新增 review 子命令
# 新增/完善 status 子命令
# 修改 approve 子命令 — 在调用 workflow.approve_artifact() 前插入审核

# 注意：先读取现有 main.py，确认其参数解析框架（argparse/click）
# 以及现有的 status 子命令是否已有部分实现
```

### 4.5 workflow.py 修改要点

```python
# __init__ 中初始化新模块
self.session_monitor = SessionMonitor(self.project_staging_dir, self.logger)
self.review_engine = ReviewEngine(self.logger)

# 不要修改现有方法签名
# 新增模块以组合方式使用
```

## 关键约束

1. **不破坏现有功能**：approve 的原有逻辑保持不变，只是前置增加审核
2. **保持参数兼容**：现有 approve 的参数不变
3. **project_staging_dir 定位**：`${VRT_WORKSPACE_ROOT}/projects/${NAME}/.staging/`
4. **VRT_WORKSPACE_ROOT**：从 `.env` 文件或环境变量读取

## 测试用例（16 条，必须全部通过）

### TC-018: pm status（7 条）

| # | 用例 | 预期 |
|---|------|------|
| 018-1 | 项目不存在 | exit ≠ 0, 错误信息 |
| 018-2 | 无子任务 | "总任务: 0", exit 0 |
| 018-3 | 正常状态 | 统计正确, exit 0 |
| 018-4 | 有卡死 | stuck 详情列表, exit 0 |
| 018-5 | 有失败 | failed 详情列表, exit 0 |
| 018-6 | --json | 合法 JSON, exit 0 |
| 018-7 | 默认输出 | 人类可读格式 |

### TC-019: pm review（5 条）

| # | 用例 | 预期 |
|---|------|------|
| 019-1 | 审核通过 | exit 0, "PASSED" + score |
| 019-2 | 审核不通过 | exit 1, "FAILED" + 阻断项 |
| 019-3 | 通过但有警告 | exit 0, warnings |
| 019-4 | 文件不存在 | exit 1/2, 错误信息 |
| 019-5 | 未知 type | exit 1/2 或用通用探针 |

### TC-020: pm approve（4 条）

| # | 用例 | 预期 |
|---|------|------|
| 020-1 | 审核通过 + approve | exit 0 |
| 020-2 | 审核不通过 → 拒绝 | exit 1, approve 不执行 |
| 020-3 | approve 需 human approval | 按现有 workflow 逻辑处理 |
| 020-4 | 前置阶段未完成 | exit 1（如果实现防跳步） |

## TDD 流程

1. **先读取现有代码**：`src/main.py` 和 `src/core/workflow.py`
2. **先写测试** → `tests/test_reliability/test_cli.py`
3. 审视测试用例（如发现现有 status 命令有特殊行为需适配）
4. **再修改实现**
5. 运行：
```bash
cd /home/ubuntu/virtual-rnd-team/skills/project-manager
python -m pytest tests/test_reliability/test_cli.py -v
```

## 产出物

| 文件 | 修改内容 |
|------|---------|
| `src/main.py` | 新增 review/status 子命令，修改 approve |
| `src/core/workflow.py` | `__init__` 初始化新模块 |
| `tests/test_reliability/test_cli.py` | CLI 命令测试 |

## 上下文参考

- 完整架构设计：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/02_architecture.md`（§4 CLI门禁集成）
- 完整 PRD：`/home/ubuntu/virtual-rnd-team/docs/reliability-requirements/analysis/01_PRD.md`（§6 CLI命令规格）
- Step 1 SessionMonitor：`steps/step1_session_monitor.md`
- Step 3 ReviewEngine：`steps/step3_review_engine.md`
- 全部测试用例：`04_test_cases.md`（TC-018~020）
