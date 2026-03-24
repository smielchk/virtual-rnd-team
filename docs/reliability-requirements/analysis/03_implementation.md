# 实施计划: Agent 可靠协作机制

> VRT Skills 工程可靠性增强 — 迭代路线图
> 
> 版本：v1.0 | 日期：2026-03-18

---

## 迭代总览

```
Iter-1: PM 状态恢复 + 子任务可见性 (3.5 天) ──┐
                                               ├─→ 核心基础
Iter-2: 超时检测 + STUCK 判定 (2.5 天) ───────┘

Iter-3: 产出物自动审核 + CLI 门禁 (4.5 天) ──→ 核心价值

Iter-4: 失败重派机制 (2 天) ────────────────→ 实用补充

Iter-5: PM 行为审计 + 防跳步门禁 (1.5 天) ──→ 可选增强
```

**总工期**：约 14 天（含可选 Iter-5）

---

## Iter-1：PM 状态恢复 + 子任务可见性

**目标**：让 PM 知道"当前在哪"和"子 agent 在做什么"

| # | 任务 | 产出 | 工期 |
|---|------|------|------|
| 1.1 | 扩展 workflow_state.json schema | 新增 current_phase、current_session_id、checkpoints 字段 | 0.5 天 |
| 1.2 | PM SKILL 新增「状态恢复协议」 | 每轮对话开始时必须读取 workflow_state.json | 0.5 天 |
| 1.3 | 创建 SessionMonitor 类 | `src/core/session_monitor.py`，实现 register/poll/query 接口 | 1 天 |
| 1.4 | session_registry.json CRUD | 实现 register_session、get_session、get_summary | (含在 1.3) |
| 1.5 | PM spawn 后写入注册表 | PM SKILL 约定 spawn 后必须 exec 写入注册表 | 0.5 天 |
| 1.6 | 实现 `openclaw pm status` 命令 | main.py 新增子命令，读取 registry 输出摘要 | 1 天 |

**验证方式**：
1. spawn 子任务后检查 session_registry.json 是否正确写入
2. 中断 PM 对话后重新开始，检查是否从 workflow_state.json 恢复正确状态
3. 运行 status 命令，检查输出格式和内容

**依赖**：无

---

## Iter-2：超时检测 + STUCK 判定

**目标**：自动发现卡死的子任务

| # | 任务 | 产出 | 工期 |
|---|------|------|------|
| 2.1 | 实现按角色差异化超时阈值 | STUCK_THRESHOLDS 配置 (BA=10min, SA=20min, Dev=40min) | 0.5 天 |
| 2.2 | 实现 detect_stuck_sessions() | 检测并标记 STUCK，记录 failureType | 1 天 |
| 2.3 | PM SKILL 细化轮询协议 | 明确轮询时机：收到人类消息时 / spawn 后等待回复时 | 0.5 天 |
| 2.4 | 轮询降级策略文档 | 在 SKILL 中说明无法主动轮询时的 fallback | 0.5 天 |

**验证方式**：
1. Mock 时间，验证 BA 10min、SA 20min、Dev 40min 阈值正确触发
2. 标记 STUCK 后检查 session_registry.json 状态更新
3. 验证降级模式下 PM 在交互点触发轮询的行为

**依赖**：Iter-1（SessionMonitor）

---

## Iter-3：产出物自动审核 + CLI 门禁

**目标**：将审核从 PM 自觉行为变为代码级强制门禁

| # | 任务 | 产出 | 工期 |
|---|------|------|------|
| 3.1 | 实现 OutputProbe 类 | `src/core/probe.py`，通用探针 + 4 个领域探针 | 1.5 天 |
| 3.2 | 实现 ReviewEngine 类 | `src/core/review_engine.py`，结构化检查 + 阻断/非阻断 | 1.5 天 |
| 3.3 | 实现 `openclaw pm review` 命令 | main.py 新增子命令，独立调用审核 | 0.5 天 |
| 3.4 | 修改 `openclaw pm approve` | 内嵌 ReviewEngine，审核不通过拒绝 approve | 1 天 |
| 3.5 | PM SKILL 修改审核流程 | 将"PM 自觉审核"改为"PM 调用 CLI 审核" | 0.5 天 |

**验证方式**：
1. 提交不完整 PRD → review 命令返回 exit 1 + 失败项列表
2. approve 不完整 PRD → 被 CLI 拒绝
3. 提交完整 PRD → review 通过，approve 成功
4. 连续 2 次 REWORK → ESCALATE 通知

**依赖**：无（可与 Iter-1/2 并行）

---

## Iter-4：失败重派机制

**目标**：子 Agent 失败后自动重派，超限升级人工

| # | 任务 | 产出 | 工期 |
|---|------|------|------|
| 4.1 | 实现 RetryDispatcher 类 | `src/core/retry_dispatcher.py`，失败分类 + 重派决策 | 1 天 |
| 4.2 | 实现增强任务指令模板 | 包含失败原因、已完成产出、特别提示 | 0.5 天 |
| 4.3 | PM SKILL 新增 §2.9 重派发协议 | 触发条件、重试策略、超限处理 | 0.5 天 |

**验证方式**：
1. 模拟 TIMEOUT 失败 → 重派成功
2. 模拟 TRUNCATED 失败 → 重派且附加完整性提示
3. 模拟 2 次失败 → 人工介入通知（包含完整失败历史）

**依赖**：Iter-1（SessionMonitor）

---

## Iter-5（可选）：PM 行为审计 + 防跳步门禁

**目标**：PM 决策可追溯，防止跳步

| # | 任务 | 产出 | 工期 |
|---|------|------|------|
| 5.1 | 创建 pm_audit_log.json | 记录 PM 关键决策 | 0.5 天 |
| 5.2 | PM SKILL 要求审计日志写入 | approve/reject 前写入 | 0.5 天 |
| 5.3 | 实现 `pm check` 防跳步 | 检查前置阶段是否完成 | 0.5 天 |

**验证方式**：
1. PM 执行 approve 后检查审计日志是否记录
2. 尝试跳过 requirement 直接 approve design → 被拒绝

**依赖**：Iter-1

---

## 并行执行策略

```
第 1 周:
  ├─ Iter-1 (3.5 天) ───────────┐
  ├─ Iter-3 前半 (OutputProbe) ─┤ 并行
  └──────────────────────────────┘

第 2 周:
  ├─ Iter-2 (2.5 天) ───────────┐
  ├─ Iter-3 后半 (ReviewEngine) ─┤ 并行
  └──────────────────────────────┘

第 3 周:
  ├─ Iter-4 (2 天)
  └─ Iter-5 (1.5 天, 可选)
```

**实际工期**：约 **10 天**（Iter-1/2/3 并行）+ **2~3.5 天**（Iter-4/5）

---

## 风险与缓解

| 风险 | 缓解 |
|------|------|
| PM 不调用 CLI 直接 approve | SKILL 强化 + 人类审查审计日志；长期考虑在 approve 流程中增加前置检查 |
| 审核误判（假阳性过高） | 迭代 1-2 周收集审核数据，调整检查项阈值 |
| OpenClaw API 变更 | 所有外部调用通过 SessionMonitor 封装，变更只需修改一处 |
| 开发资源不足 | Iter-1/3 优先交付，其他迭代可延后 |

---

## 相关文档

- PRD：`01_PRD.md`
- 架构设计：`02_architecture.md`
- 分析报告：`../tianqing_可靠性分析报告.md`
- 其他分析：`../claude_可靠性分析报告.md`、`../kiro_可靠性分析报告.md`、`../reliability_collaboration_analysis.md`

---

_版本: v1.0 | 作者: 天清 🐘 | 日期: 2026-03-18_
