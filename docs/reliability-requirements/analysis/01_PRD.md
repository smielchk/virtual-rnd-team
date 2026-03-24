# PRD: Agent 可靠协作机制

> 项目：VRT Skills 工程可靠性增强
> 
> 版本：v1.0 | 日期：2026-03-18 | 状态：DRAFT

---

## 1. 背景

### 1.1 现有系统

VRT（虚拟研发团队）Skills 工程已实现基于 OpenClaw 平台的多 Agent 协作研发流程：

- **PM（主 Agent）**：通过 `sessions_spawn` 编排子 Agent，管理研发流水线
- **BA（analyst-agent）**：需求分析，产出 PRD
- **SA（architect-agent）**：系统设计、代码评审，产出设计文档和评审报告
- **Dev & QA（devops-agent）**：功能实现和测试验证

当前已具备的基础设施：agentId 必填、人类硬门禁、sha256 指纹校验、需求 ID 追溯审计、.staging 暂存区、环境自愈。

### 1.2 问题陈述

实际验证过程中发现以下可靠性问题：

#### P1：子 Agent 执行异常（卡死/失败）
- API 响应慢或执行耗时命令导致子 Agent 卡死
- 输出截断、API 限流导致子 Agent 失败
- 无超时检测、无重试机制

#### P2：PM（主 Agent）审核不可靠
- PM 自身是 LLM，存在确认偏差（Confirmation Bias）
- 审核流于形式，看到文件存在就通过
- SKILL 定义的审核协议是软约束，PM 可能跳过

#### P3：状态不透明
- `workflow_state.json` 只记录 artifact 状态，不记录 session 生命周期
- PM 对话轮次多后可能丢失上下文，混淆当前阶段
- 无子任务状态持久化，无法跨轮次追溯

#### P4：无恢复路径
- 子 Agent 失败后无重派机制
- PM 忘记轮询子 Agent 状态
- 无"一键恢复"的中断恢复能力

### 1.3 核心设计理念

> **不信任 PM 的自觉性。所有关键决策点必须有代码级硬约束，而不是依赖 PM 遵守 SKILL 协议。**

从"PM 靠自觉遵守规则"转变为"系统靠门禁阻止错误推进"。

---

## 2. 目标

### 2.1 总体目标

构建一套不依赖 PM 自觉性的可靠协作机制，确保多 Agent 研发流水线在异常情况下仍能正确推进或安全降级。

### 2.2 成功指标

| 指标 | 定义 | 目标 |
|------|------|------|
| 任务完成率 | completed / (completed + STUCK + FAILED) | ≥95% |
| STUCK 发现时延 | 卡死到标记 STUCK 的时间 | ≤角色阈值 + 5min |
| 重试成功率 | 重试后 completed / 总重试次数 | ≥70% |
| 审核拦截率 | 被自动审核拦截的劣质产出 / 总产出 | 漏过率 ≤5% |
| 人工介入率 | 需人工介入的 session / 总 session | ≤15% |
| PM 决策准确率 | PM 的 approve/reject 与 CLI 结果一致的比例 | ≥90% |
| 状态恢复成功率 | PM 中断恢复后正确回到上次阶段的比例 | ≥95% |

---

## 3. 功能需求

### [REQ_RELIABILITY_001] PM 状态恢复机制

**优先级**：P0 | **迭代**：Iter-1

**描述**：PM 在每轮对话开始时，必须从物理文件恢复当前项目状态，而不是依赖对话记忆。

**验收标准**：
- [AC-001-1] `workflow_state.json` 扩展 `current_phase`、`current_session_id`、`checkpoints` 字段
- [AC-001-2] PM SKILL 包含"状态恢复协议"：每轮对话开始时必须先读取 workflow_state.json
- [AC-001-3] 对话中断后，PM 能通过读取文件精确恢复到上次状态
- [AC-001-4] 每次 phase 完成时写入检查点（checkpoint），包含 phase、status、approved_at、artifacts、session_id

### [REQ_RELIABILITY_002] 子任务注册与可见性

**优先级**：P0 | **迭代**：Iter-1

**描述**：每个通过 `sessions_spawn` 派发的子任务必须注册到持久化文件中，支持状态查询和历史追溯。

**验收标准**：
- [AC-002-1] 创建 `session_registry.json`，记录每个子任务的完整生命周期
- [AC-002-2] `sessions_spawn` 成功后，PM 必须将 session 信息写入注册表
- [AC-002-3] 注册表包含：sessionId、agentId、phase、label、status、spawnedAt、lastActivityAt、completedAt、retryCount、failureType、expectedArtifacts、actualArtifacts、retryHistory、parentId
- [AC-002-4] 提供 `openclaw pm status` CLI 命令，输出项目健康状态摘要
- [AC-002-5] status 命令显示：总任务数、运行中、已完成、卡死、失败的统计，以及卡死/失败任务的详情

### [REQ_RELIABILITY_003] 超时检测与 STUCK 判定

**优先级**：P1 | **迭代**：Iter-2

**描述**：按角色差异化超时阈值自动检测僵尸任务并标记 STUCK。

**验收标准**：
- [AC-003-1] 超时阈值按角色差异化：BA(10min)、SA(20min)、Dev/QA(40min)、默认(30min)
- [AC-003-2] `detect_stuck_sessions()` 方法能正确检测并标记 STUCK 状态
- [AC-003-3] 标记 STUCK 时记录 failureType = TIMEOUT 和具体 idle 时长
- [AC-003-4] PM SKILL 细化轮询协议，明确轮询时机和 STUCK 处理流程
- [AC-003-5] 轮询策略支持降级：如果无法主动轮询，绑定到 PM 自然交互点（收到人类消息时）

### [REQ_RELIABILITY_004] 产出物自动审核（代码级硬约束）

**优先级**：P0 | **迭代**：Iter-3

**描述**：将产出物审核从"PM 自觉行为"转变为"CLI 门禁强制执行"。PM 调用 `openclaw pm approve` 时，CLI 内部自动执行 ReviewEngine，不通过则 exit 1，PM 无法绕过。

**验收标准**：
- [AC-004-1] 实现 ReviewEngine 类，支持 5 种产出物类型的结构化审核：
  - requirements（PRD）：REQ 锚点、验收标准、截断检测
  - design（设计文档）：PRD ID 引用、接口定义、增量模式下 design_manifest
  - src（源码）：traceability_manifest 存在、敏感信息检测
  - review（评审报告）：SA 物理签章 [SA_APPROVED]/[SA_REJECTED]
  - test（测试报告）：PASS/FAIL 总结、回归测试结果
- [AC-004-2] 检查项分为**阻断项**（blocking）和**非阻断项**（non-blocking）
- [AC-004-3] 审核决策规则：任意阻断项失败 → REWORK；同一任务连续 2 次 REWORK → ESCALATE
- [AC-004-4] 实现 OutputProbe 类，检测产出物完整性（截断标记、未闭合代码块、文件过短）
- [AC-004-5] **`openclaw pm approve` CLI 内部集成 ReviewEngine**：approve 前自动执行审核，审核不通过直接拒绝（exit 1）
- [AC-004-6] PM 无法绕过 CLI 门禁直接批准产出物

### [REQ_RELIABILITY_005] 产出完整性探针

**优先级**：P1 | **迭代**：Iter-3

**描述**：检测子 Agent 产出物是否完整（非截断），防止不完整内容流入下游。

**验收标准**：
- [AC-005-1] 通用探针：文件存在性、最小文件大小（200B）、代码块闭合、截断标记检测
- [AC-005-2] PRD 专用探针：REQ 锚点存在性、核心章节完整性
- [AC-005-3] 设计文档专用探针：API/接口章节、Mermaid 图表闭合
- [AC-005-4] 评审报告专用探针：SA 物理签章存在性
- [AC-005-5] 探针集成到 ReviewEngine，作为审核前置检查

### [REQ_RELIABILITY_006] 失败重派机制

**优先级**：P1 | **迭代**：Iter-4

**描述**：子 Agent 失败后，PM 按照协议自动重派任务，超过上限后升级人工。

**验收标准**：
- [AC-006-1] 重试上限：同一任务最多重试 **1 次**
- [AC-006-2] 失败分类：TIMEOUT、TRUNCATED、API_RATE_LIMIT、UNKNOWN 四类
- [AC-006-3] 不同失败类型的重派策略：
  - TIMEOUT：直接重派
  - TRUNCATED：重派 + 附加"请确保输出完整"提示
  - API_RATE_LIMIT：退避 60s 后重派
  - UNKNOWN：标准重派
- [AC-006-4] 重派发指令模板包含：上次失败原因、已完成产出列表、原始任务
- [AC-006-5] 超过重试上限后，PM 必须向人类专家发送结构化通知（包含完整失败历史）
- [AC-006-6] PM SKILL 新增 §2.9 重派发协议

### [REQ_RELIABILITY_007] 人类专家快捷新手

**优先级**：P2 | **迭代**：Iter-4

**描述**：流程挂起需要人工介入时，提供结构化的选项而非仅仅通知。

**验收标准**：
- [AC-007-1] 人工介入通知包含可选操作：
  1. 跳过此阶段，继续下一步（标注风险）
  2. 修改任务指令后重派（PM 生成建议修改）
  3. 取消当前需求
  4. 查看详细日志
- [AC-007-2] 人类选择后，PM 按照选择执行对应操作

### [REQ_RELIABILITY_008] PM 行为审计日志

**优先级**：P2 | **迭代**：Iter-5（可选）

**描述**：记录 PM 的每次关键决策，供人类事后审查。

**验收标准**：
- [AC-008-1] 创建 `pm_audit_log.json`，记录 PM 的审核通过/拒绝、spawn、流转等关键决策
- [AC-008-2] 每条记录包含：timestamp、action_type、target、decision、reason
- [AC-008-3] PM SKILL 要求 PM 在每次 approve/reject 前写入审计记录

### [REQ_RELIABILITY_009] 防跳步门禁

**优先级**：P2 | **迭代**：Iter-5（可选）

**描述**：防止 PM 跳过必需的研发阶段。

**验收标准**：
- [AC-009-1] `openclaw pm check` 命令不仅检查当前阶段是否完成，还检查前置阶段是否已完成
- [AC-009-2] 尝试跳过阶段时返回明确的错误信息和 exit code 1

---

## 4. 非功能需求

### [NFR-001] 零新外部依赖
所有新模块仅使用 Python 标准库（`pathlib`、`json`、`fcntl`、`re`、`datetime`、`dataclasses`、`enum`、`logging`）。

### [NFR-002] 向后兼容
`WorkflowManager` 现有接口不变，新模块以组合方式集成。已有项目无需迁移。

### [NFR-003] 文件锁一致性
`session_registry.json` 读写沿用 `fcntl.flock` 模式（与 `workflow_state.json` 一致）。

### [NFR-004] 降级兼容
当 OpenClaw 平台能力不足时（如无 `sessions_list`、无 `sessions_cancel`），系统应能降级运行，不影响核心流程。

| 平台能力缺失 | 降级策略 |
|------------|---------|
| 无 `sessions_list` | 子 agent 通过消息回执通知 PM，不主动轮询；审核仍可正常执行 |
| 无 `sessions_cancel` | 标记 STUCK 后逻辑取消，不再等待该 session |
| 无 session 状态推送 | 保持 PM 交互点触发轮询模式 |

### [NFR-005] 性能
- session_registry.json 读写延迟 < 50ms
- ReviewEngine 单次审核延迟 < 2s
- 不影响现有 workflow.py 的执行性能

---

## 5. 数据结构定义

### 5.1 session_registry.json（新增）

```json
{
  "schema_version": "1.0",
  "project_id": "AgentEngine-dev",
  "updated_at": "ISO8601",
  "sessions": [
    {
      "sessionId": "string (OpenClaw session ID)",
      "agentId": "analyst-agent | architect-agent | devops-agent",
      "phase": "requirement | design | dev | test",
      "label": "string (任务标签，便于人类识别)",
      "taskSummary": "string (前200字摘要)",
      "spawnedAt": "ISO8601",
      "lastActivityAt": "ISO8601",
      "completedAt": "ISO8601 | null",
      "status": "SPAWNED | RUNNING | COMPLETED | STUCK | FAILED | RETRYING | CANCELLED",
      "failureType": "TIMEOUT | TRUNCATED | API_RATE_LIMIT | UNKNOWN | null",
      "retryCount": 0,
      "retryHistory": [
        {
          "attempt": 1,
          "reason": "TIMEOUT",
          "retriedAt": "ISO8601",
          "newSessionId": "string"
        }
      ],
      "expectedArtifacts": ["path/to/artifact1.md"],
      "actualArtifacts": ["path/to/artifact1.md"],
      "parentId": "string | null (重试链追踪)"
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

### 5.2 workflow_state.json（扩展字段）

在现有结构基础上新增：

```json
{
  "project_mode": "standard | incremental",
  "version": "3.9.0+",
  "current_phase": "requirement | design | dev | test | promote",
  "current_session_id": "string | null",
  "checkpoints": [
    {
      "phase": "requirement",
      "status": "APPROVED",
      "approvedAt": "ISO8601",
      "artifacts": ["LOGIN_spec.md"],
      "sessionId": "sess_abc123"
    }
  ],
  "artifacts": { "..." }
}
```

### 5.3 pm_audit_log.json（新增，Iter-5）

```json
{
  "entries": [
    {
      "timestamp": "ISO8601",
      "action": "approve | reject | spawn | phase_transition",
      "target": "LOGIN_spec.md | analyst-agent",
      "decision": "APPROVED | REJECTED",
      "reason": "string",
      "reviewResult": { "score": 0.85, "blockingFailures": [] }
    }
  ]
}
```

---

## 6. CLI 命令规格

### 6.1 `openclaw pm status`

```
用法: openclaw pm status --repo [NAME] [--json]

功能: 显示项目子任务健康状态摘要

输出:
  📊 项目健康状态: AgentEngine-dev
     总任务: 2    运行中: 1    已完成: 0    卡死: 1    失败: 0
  
  ⚠️ 卡死任务:
     - [analyst-agent] PRD for LOGIN (idle=35min)
  
  ❌ 失败任务:
     - Design for LOGIN: 输出截断

Exit Code: 0
```

### 6.2 `openclaw pm review`

```
用法: openclaw pm review --repo [NAME] --artifact [PATH] --type [requirements|design|src|review|test]

功能: 对指定产出物执行自动审核

输出:
  ✅ Review PASSED [requirements] - score: 0.83
  ⚠️ Warnings: [PRD-03] 用户故事格式不完整
  -- 或 --
  🚨 Review FAILED [requirements] - score: 0.50
  Blocking Failures:
    - [PRD-01] 未发现需求锚点 [REQ_xxx]
    - [PRD-06] 文件末尾截断
  Recommendation: REWORK

Exit Code: 0 (通过) | 1 (不通过)
```

### 6.3 `openclaw pm approve`（修改）

```
修改: 在现有 approve 逻辑前，自动执行 ReviewEngine 检查对应类型的产出物。
      如果 review 不通过，拒绝 approve 并输出失败原因。
```

---

## 7. 审核检查清单

### 7.1 PRD 审核（BA 产出）

| ID | 检查项 | 阻断 |
|----|--------|------|
| PRD-01 | 物理文件存在且路径正确 | 🚫 |
| PRD-02 | 包含 `[REQ_[FEATURE]_xxx]` 格式锚点，数量 ≥ 1 | 🚫 |
| PRD-03 | 每个需求点有验收标准 (AC) | 🚫 |
| PRD-04 | 核心章节完整（背景/目标/功能） | ⚠️ |
| PRD-05 | 使用简体中文 | ⚠️ |
| PRD-06 | 文件末尾无截断标记、代码块已闭合 | 🚫 |

### 7.2 设计文档审核（SA 产出）

| ID | 检查项 | 阻断 |
|----|--------|------|
| DES-01 | 物理文件存在且路径正确 | 🚫 |
| DES-02 | 引用了 PRD 中的 REQ ID | 🚫 |
| DES-03 | 包含架构图或时序图（Mermaid） | ⚠️ |
| DES-04 | 定义了接口/数据结构 | 🚫 |
| DES-05 | 增量模式：design_manifest.md 存在 | 🚫 |
| DES-06 | 文件末尾无截断标记 | 🚫 |

### 7.3 代码审核（Dev 产出）

| ID | 检查项 | 阻断 |
|----|--------|------|
| SRC-01 | 源码目录存在 | 🚫 |
| SRC-02 | traceability_manifest.md 存在 | 🚫 |
| SRC-03 | 追溯差集为空（audit 通过） | 🚫 |
| SRC-04 | 存在对应的测试文件 | ⚠️ |
| SRC-05 | 无硬编码密钥或敏感信息 | 🚫 |

### 7.4 评审报告审核（SA CR 产出）

| ID | 检查项 | 阻断 |
|----|--------|------|
| CR-01 | 物理文件存在 | 🚫 |
| CR-02 | 末尾包含 `[SA_APPROVED]` 或 `[SA_REJECTED]` | 🚫 |
| CR-03 | 若 REJECTED，明确指出问题位置 | 🚫 |

### 7.5 测试报告审核（QA 产出）

| ID | 检查项 | 阻断 |
|----|--------|------|
| QA-01 | 物理文件存在 | 🚫 |
| QA-02 | 明确标注 PASS / FAIL 总结 | 🚫 |
| QA-03 | 覆盖率数据存在 | ⚠️ |
| QA-04 | 回归测试结果包含 | 🚫 |

---

## 8. 决策记录

| 决策点 | 最终方案 | 理由 |
|--------|---------|------|
| 重试上限 | 1 次 | 保守安全；2 次失败大概率是指令本身有问题；快速升级人工更高效 |
| 超时阈值 | 按角色差异化 | 不同角色合理执行时间差异大（BA 5-10min vs Dev 30-60min） |
| 失败分类 | 4 类 | 不同类型需要不同恢复策略 |
| 审核执行 | CLI 门禁硬约束 | PM 自身不可靠，不能依赖其自觉性 |
| 审核检查 | 阻断/非阻断分级 | 区分"必须修"和"最好改" |
| 数据文件 | session_registry.json | 语义清晰，与 workflow_state.json 风格一致 |
| 模块划分 | SessionMonitor + OutputProbe + ReviewEngine | 单一职责，各迭代独立可交付 |

---

_版本: v1.0 | 作者: 天清 🐘 | 日期: 2026-03-18_
