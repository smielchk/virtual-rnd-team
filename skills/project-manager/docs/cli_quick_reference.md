# CLI 命令速查表

> **版本**：v1.0  
> **更新日期**：2026-03-23  
> **对应代码版本**：v3.9.0  
> **维护者**：DevOps Agent

---

## 变更历史

| 版本 | 日期 | 变更内容 | 作者 |
|-----|------|---------|------|
| v1.0 | 2026-03-23 | 初始版本 | DevOps Agent |

---

## 命令总览

| 分类 | 命令 | 说明 | 优先级 |
|------|------|------|--------|
| 项目管理 | `init` | 初始化项目工作区 | P0 |
| 项目管理 | `status` | 显示项目健康状态 | P1 |
| 项目管理 | `promote` | 原子晋升到基线 | P0 |
| 质量门禁 | `approve` | 人类专家审批 | P0 |
| 质量门禁 | `check` | 验证审批锁状态 | P0 |
| 质量门禁 | `audit` | 需求追溯扫描 | P0 |
| 质量门禁 | `review` | 自动审核产出物 | P0 |
| 需求管理 | `scaffold` | 生成锚定需求文档 | P1 |
| 阶段管理 | `phase-advance` | 推进到指定阶段 | P1 |
| 状态管理 | `state-get` | 获取当前工作流状态 | P1 |
| 状态管理 | `state-recover` | 恢复工作流状态 | P2 |
| Session管理 | `session-register` | 注册子任务会话 | P0 |
| Session管理 | `session-poll` | 轮询更新会话状态 | P1 |
| Session管理 | `session-complete` | 标记会话完成 | P0 |
| Session管理 | `session-fail` | 标记会话失败 | P0 |
| Session管理 | `session-detect-stuck` | 检测卡死会话 | P2 |
| 失败重派 | `retry-classify` | 失败分类 | P0 |
| 失败重派 | `retry-decide` | 重试决策 | P0 |
| 失败重派 | `retry-prepare` | 准备重派任务 | P0 |
| 失败重派 | `retry-notify` | 生成人工介入通知 | P0 |

---

## 项目管理命令

### init - 初始化项目工作区

**用法**：
```bash
pm init --repo <项目名> [--desc <描述>] [--mode <模式>]
```

**参数**：
- `--repo` (必填)：项目名称或完整路径（如 `my-project` 或 `namespace/my-project`）
- `--desc` (可选)：项目描述
- `--mode` (可选)：项目模式，`standard`（全新项目）或 `incremental`（存量项目）。不指定时自动检测

**示例**：
```bash
# 全新项目
pm init --repo my-project --mode standard

# 存量项目（自动检测模式）
pm init --repo my-project

# 带描述
pm init --repo my-project --desc "智能助手项目"
```

**返回**：
- 成功：创建 `.staging/` 目录结构和 `workflow_state.json`
- 失败：错误码 1（参数错误）或 5（内部错误）

---

### status - 显示项目健康状态

**用法**：
```bash
pm status --repo <项目名> [--json]
```

**参数**：
- `--repo` (必填)：项目名称
- `--json` (可选)：以 JSON 格式输出

**示例**：
```bash
# 人类可读格式
pm status --repo my-project

# JSON 格式（适合脚本处理）
pm status --repo my-project --json
```

**返回**：
```json
{
  "project": "my-project",
  "statistics": {
    "total": 5,
    "running": 1,
    "completed": 3,
    "stuck": 0,
    "failed": 1
  },
  "stuck_sessions": [],
  "failed_sessions": [
    {
      "sessionId": "agent:devops-agent:subagent:123",
      "label": "实现登录功能",
      "lastError": "TIMEOUT"
    }
  ]
}
```

---

### promote - 原子晋升到基线

**用法**：
```bash
pm promote --repo <项目名>
```

**参数**：
- `--repo` (必填)：项目名称

**示例**：
```bash
pm promote --repo my-project
```

**返回**：
- 成功：将 `.staging/` 中的产出物晋升到基线目录
- 失败：错误码 1（参数错误）或 5（内部错误）

---

## 质量门禁命令

### approve - 人类专家审批

**用法**：
```bash
pm approve --repo <项目名> --phase <阶段>
```

**参数**：
- `--repo` (必填)：项目名称
- `--phase` (必填)：阶段名称，可选值：
  - `discovery` - 发现阶段
  - `requirement` - 需求阶段
  - `design` - 设计阶段
  - `dev` - 开发阶段
  - `test` - 测试阶段

**行为**：
1. 自动运行 ReviewEngine 审核产出物
2. 审核通过后记录审批状态到 `approval_history.json`
3. 自动推进到下一阶段

**示例**：
```bash
# 审批需求阶段
pm approve --repo my-project --phase requirement

# 审批设计阶段
pm approve --repo my-project --phase design
```

**返回**：
- 成功：`✅ UNLOCKED: requirement`
- 失败：错误码 35（审核失败）或 1（参数错误）

---

### check - 验证审批锁状态

**用法**：
```bash
pm check --repo <项目名> --phase <阶段>
```

**参数**：
- `--repo` (必填)：项目名称
- `--phase` (必填)：要检查的阶段

**示例**：
```bash
pm check --repo my-project --phase requirement
```

**返回**：
- 通过（Exit Code 0）：`✅ GATE OPEN: Phase requirement approved`
- 未通过（Exit Code 1）：`❌ GATE CLOSED: Phase requirement not approved`

---

### audit - 需求追溯扫描

**用法**：
```bash
pm audit --repo <项目名> --source <源文件> --target <目标文件>
```

**参数**：
- `--repo` (必填)：项目名称
- `--source` (必填)：源文件路径（通常是 PRD）
- `--target` (必填)：目标文件路径（通常是 design_manifest.md）

**示例**：
```bash
pm audit --repo my-project \
  --source .staging/specs/LOGIN_spec.md \
  --target .staging/design_manifest.md
```

**返回**：
- 通过：所有需求 ID 都已映射
- 失败：显示缺失的需求 ID

---

### review - 自动审核产出物

**用法**：
```bash
pm review --repo <项目名> --artifact <产出物路径> --type <类型>
```

**参数**：
- `--repo` (必填)：项目名称
- `--artifact` (必填)：产出物文件路径
- `--type` (必填)：产出物类型，可选值：
  - `requirements` - 需求文档
  - `design` - 设计文档
  - `src` - 源代码
  - `review` - 评审报告
  - `test` - 测试报告

**示例**：
```bash
# 审核需求文档
pm review --repo my-project \
  --artifact .staging/specs/LOGIN_spec.md \
  --type requirements

# 审核设计文档
pm review --repo my-project \
  --artifact .staging/design/LOGIN_design.md \
  --type design
```

**返回**：
```json
{
  "passed": true,
  "score": 0.85,
  "blocking_failures": [],
  "non_blocking_warnings": ["建议添加更多边界情况说明"]
}
```

---

## 阶段管理命令

### phase-advance - 推进到指定阶段

**用法**：
```bash
pm phase-advance --repo <项目名> --phase <目标阶段> [--session-id <会话ID>] [--force --reason <原因>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--phase` (必填)：目标阶段
- `--session-id` (可选)：当前会话 ID，默认 `agent:pm:main`
- `--force` (可选)：强制跳过阶段转换验证
- `--reason` (使用 `--force` 时必填)：强制操作的原因说明

**示例**：
```bash
# 正常推进
pm phase-advance --repo my-project --phase design

# 强制跳过（需要说明原因）
pm phase-advance --repo my-project --phase test --force --reason "紧急修复，跳过设计阶段"
```

**返回**：
```json
{
  "current_phase": "design",
  "previous_phase": "requirement",
  "session_id": "agent:pm:main",
  "timestamp": "2026-03-23T15:30:00Z"
}
```

**错误码**：
- 30：非法阶段转换
- 31：阶段不存在
- 32：阶段不允许回退
- 33：阶段不允许跳过

---

## 状态管理命令

### state-get - 获取当前工作流状态

**用法**：
```bash
pm state-get --repo <项目名> [--format <格式>] [--include-history]
```

**参数**：
- `--repo` (必填)：项目名称
- `--format` (可选)：输出格式，`json` 或 `summary`，默认 `json`
- `--include-history` (可选)：包含完整的检查点历史

**示例**：
```bash
# JSON 格式
pm state-get --repo my-project

# 摘要格式
pm state-get --repo my-project --format summary

# 包含历史
pm state-get --repo my-project --include-history
```

**返回**：
```json
{
  "project_mode": "standard",
  "version": "3.9.0+",
  "current_phase": "design",
  "current_session_id": "agent:architect-agent:subagent:12345",
  "artifacts": {
    "LOGIN_spec.md": {
      "type": "requirements",
      "status": "APPROVED",
      "staging_path": ".staging/specs/LOGIN_spec.md"
    }
  },
  "checkpoints_summary": "2 个检查点"
}
```

---

### state-recover - 恢复工作流状态

**用法**：
```bash
pm state-recover --repo <项目名> [--checkpoint-id <检查点ID>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--checkpoint-id` (可选)：指定恢复的检查点，不指定则使用最新

**示例**：
```bash
# 显示恢复建议
pm state-recover --repo my-project

# 从指定检查点恢复
pm state-recover --repo my-project --checkpoint-id cp_001
```

---

## Session 管理命令

### session-register - 注册子任务会话

**用法**：
```bash
pm session-register --repo <项目名> --session-id <会话ID> --agent <代理ID> --phase <阶段> --label <标签> [--summary <摘要>] [--expected-artifacts <产出物列表>] [--parent-id <父会话ID>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：OpenClaw 会话 ID，格式 `agent:<type>:subagent:<id>`
- `--agent` (必填)：代理 ID，可选值：
  - `analyst-agent` - 分析师（BA）
  - `architect-agent` - 架构师（SA）
  - `devops-agent` - 开发/测试（Dev/QA）
- `--phase` (必填)：所属阶段
- `--label` (必填)：任务标签（供人类识别）
- `--summary` (可选)：任务摘要（截断至 200 字符）
- `--expected-artifacts` (可选)：预期产出物路径列表
- `--parent-id` (可选)：父会话 ID（用于重试链）

**示例**：
```bash
# 注册分析师任务
pm session-register \
  --repo my-project \
  --session-id "agent:analyst-agent:subagent:12345" \
  --agent "analyst-agent" \
  --phase "requirement" \
  --label "编写登录功能 PRD" \
  --summary "分析用户登录需求，输出 PRD 文档"

# 注册架构师任务
pm session-register \
  --repo my-project \
  --session-id "agent:architect-agent:subagent:67890" \
  --agent "architect-agent" \
  --phase "design" \
  --label "设计登录模块架构" \
  --expected-artifacts ".staging/design/LOGIN_design.md" ".staging/design_manifest.md"
```

**返回**：
```json
{
  "sessionId": "agent:analyst-agent:subagent:12345",
  "agentId": "analyst-agent",
  "phase": "requirement",
  "label": "编写登录功能 PRD",
  "status": "RUNNING",
  "createdAt": "2026-03-23T15:30:00Z",
  "lastActivityAt": "2026-03-23T15:30:00Z"
}
```

**错误码**：
- 10：session_id 已存在
- 1：参数为空或格式错误

---

### session-poll - 轮询更新会话状态

**用法**：
```bash
pm session-poll --repo <项目名> --session-id <会话ID> [--status <状态>] [--progress <进度描述>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：会话 ID
- `--status` (可选)：新状态，可选值：`RUNNING`, `COMPLETED`, `FAILED`
- `--progress` (可选)：进度描述

**示例**：
```bash
pm session-poll \
  --repo my-project \
  --session-id "agent:analyst-agent:subagent:12345" \
  --status "RUNNING" \
  --progress "正在分析需求第 3 节"
```

**返回**：更新后的会话信息

---

### session-complete - 标记会话完成

**用法**：
```bash
pm session-complete --repo <项目名> --session-id <会话ID> [--artifacts <产出物列表>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：会话 ID
- `--artifacts` (可选)：实际产出物路径列表

**示例**：
```bash
pm session-complete \
  --repo my-project \
  --session-id "agent:analyst-agent:subagent:12345" \
  --artifacts ".staging/specs/LOGIN_spec.md"
```

**返回**：
```json
{
  "sessionId": "agent:analyst-agent:subagent:12345",
  "status": "COMPLETED",
  "completedAt": "2026-03-23T16:00:00Z",
  "artifacts": [".staging/specs/LOGIN_spec.md"]
}
```

---

### session-fail - 标记会话失败

**用法**：
```bash
pm session-fail --repo <项目名> --session-id <会话ID> --error <错误信息> [--error-type <错误类型>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：会话 ID
- `--error` (必填)：错误信息
- `--error-type` (可选)：错误类型，默认 `UNKNOWN`，可选值：
  - `TIMEOUT` - 执行超时
  - `TRUNCATED` - 输出被截断
  - `API_RATE_LIMIT` - API 限流
  - `UNKNOWN` - 未知原因

**示例**：
```bash
pm session-fail \
  --repo my-project \
  --session-id "agent:devops-agent:subagent:12345" \
  --error "编译失败：缺少依赖" \
  --error-type "UNKNOWN"
```

**返回**：更新后的会话信息（状态为 FAILED）

---

### session-detect-stuck - 检测卡死会话

**用法**：
```bash
pm session-detect-stuck --repo <项目名> [--timeout <超时秒数>]
```

**参数**：
- `--repo` (必填)：项目名称
- `--timeout` (可选)：超时秒数（覆盖默认阈值）

**示例**：
```bash
# 使用默认阈值
pm session-detect-stuck --repo my-project

# 自定义超时（5分钟）
pm session-detect-stuck --repo my-project --timeout 300
```

**返回**：
```json
{
  "stuck_count": 1,
  "stuck_sessions": [
    {
      "sessionId": "agent:architect-agent:subagent:12345",
      "agentId": "architect-agent",
      "label": "设计系统架构",
      "status": "STUCK",
      "lastActivityAt": "2026-03-23T14:00:00Z"
    }
  ]
}
```

---

## 失败重派命令

### retry-classify - 失败分类

**用法**：
```bash
pm retry-classify --repo <项目名> --session-id <会话ID>
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：失败的会话 ID

**示例**：
```bash
pm retry-classify \
  --repo my-project \
  --session-id "agent:devops-agent:subagent:12345"
```

**返回**：
```json
{
  "session_id": "agent:devops-agent:subagent:12345",
  "failure_type": "TIMEOUT",
  "retryable": true
}
```

---

### retry-decide - 重试决策

**用法**：
```bash
pm retry-decide --repo <项目名> --session-id <会话ID>
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：失败的会话 ID

**示例**：
```bash
pm retry-decide \
  --repo my-project \
  --session-id "agent:devops-agent:subagent:12345"
```

**返回**：
```json
{
  "session_id": "agent:devops-agent:subagent:12345",
  "should_retry": true,
  "reason": "retryCount(0) < MAX_RETRIES(1)",
  "retry_count": 0,
  "max_retries": 1,
  "backoff_seconds": 10
}
```

---

### retry-prepare - 准备重派任务

**用法**：
```bash
pm retry-prepare --repo <项目名> --session-id <会话ID> --original-task <原始任务描述>
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：失败的会话 ID
- `--original-task` (必填)：原始任务描述

**示例**：
```bash
pm retry-prepare \
  --repo my-project \
  --session-id "agent:devops-agent:subagent:12345" \
  --original-task "实现用户登录功能，包含表单验证和 API 集成"
```

**返回**：
```json
{
  "session_id": "agent:devops-agent:subagent:12345",
  "should_retry": true,
  "new_session_id": "agent:devops-agent:subagent:12345:retry:1",
  "backoff_seconds": 10,
  "enhanced_task": "【重试提示】上次执行因 TIMEOUT 失败。请优先完成核心功能...",
  "reason": "TIMEOUT 可重试"
}
```

---

### retry-notify - 生成人工介入通知

**用法**：
```bash
pm retry-notify --repo <项目名> --session-id <会话ID>
```

**参数**：
- `--repo` (必填)：项目名称
- `--session-id` (必填)：需要人工介入的会话 ID

**示例**：
```bash
pm retry-notify \
  --repo my-project \
  --session-id "agent:devops-agent:subagent:12345"
```

**返回**：
```json
{
  "session_id": "agent:devops-agent:subagent:12345",
  "notification": "# 人工介入通知\n\n## 任务信息\n...",
  "file_path": ".staging/notifications/human_intervention_xxx_20260323153000.md"
}
```

---

## 错误处理

所有命令的错误码详见 [错误码参考](error_codes.md)。

通用错误码：
- `0` - 成功
- `1` - 参数错误
- `5` - 内部错误

---

_文档版本: v1.0 | 日期: 2026-03-23_
