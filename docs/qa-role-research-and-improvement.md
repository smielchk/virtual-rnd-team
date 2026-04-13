# virtual-rnd-team QA 角色调研分析与改进方案

> **文档性质**: 持续完善的调研与设计文档
> **创建时间**: 2026-04-10
> **状态**: 🔄 讨论中
> **核心痛点**: 开发者随手抛给AI一个需求，AI噼里啪啦生成代码，跑通即视为完成。三个月后代码库变成难以维护的"屎山"，调试时间呈指数级增长，团队新成员面对缺乏文档和测试的代码无从下手。

---

## 1. 痛点定义

当前 AI 辅助开发模式的通病：

- **短期高效，长期灾难** — 快速产出掩盖了质量债务的积累
- **代码库退化** — 缺乏系统性审查导致技术债指数级增长
- **知识断层** — 解决方案不沉淀，同类问题反复出现
- **缺乏多维审查** — 功能"跑通" ≠ 生产就绪（安全、性能、可维护性等维度被忽略）
- **测试后置** — 先写代码再补测试，测试只是"确认代码能跑"而非"验证代码应该做什么"

---

## 2. 调研：Compound Engineering

### 2.1 来源

- **项目**: [EveryInc/compound-engineering-plugin](https://github.com/EveryInc/compound-engineering-plugin)
- **GitHub Stars**: 9,300+
- **创建者**: Dan Shipper & Kieran Klaassen @ Every
- **实际应用**: Every 公司用此工作流运营 5 个产品（Cora, Monologue, Sparkle, Spiral, Every.to），团队规模极小

### 2.2 核心哲学

> **每一个工程单元的产出，应该让下一个工程单元更简单，而不是更难。**

传统开发 vs Compound Engineering：

| 维度 | 传统开发 | Compound Engineering |
|------|---------|---------------------|
| 知识积累 | 技术债累积 → 越来越慢 | 经验复利 → 越来越快 |
| 时间分配 | 80%编码，20%思考 | **80%规划与审查，20%编码** |
| Bug修复 | 修一个忘一个 | 修复后固化模式，消除整类Bug |

### 2.3 核心工作流

```
Brainstorm → Plan → Work → Review → Compound → Repeat
                ↑                              │
                └──────────────────────────────┘
```

四个阶段各有对应命令：

| 命令 | 阶段 | 作用 |
|------|------|------|
| `/ce:brainstorm` | 头脑风暴 | 交互式需求澄清，探索2-3种方案 |
| `/ce:plan` | 规划 | 并行研究（repo历史+框架文档+最佳实践）→ 结构化计划 |
| `/ce:work` | 执行 | 严格按计划执行，每步验证，worktree隔离 |
| `/ce:review` | 审查 | **15个专项reviewer并行审查** |
| `/ce:compound` | 复利 | **灵魂步骤** — 固化经验，让未来更简单 |

### 2.4 `/ce:review` — 多Agent并行审查（核心亮点）

15个专项reviewer按关注点分类并行运行：

| 类别 | Agent | 审查焦点 |
|------|-------|---------|
| **安全** | `security-sentinel` | OWASP Top 10, 注入, 认证漏洞 |
| **性能** | `performance-oracle` | N+1查询, 缺失索引, 缓存策略 |
| **架构** | `architecture-strategist` | 系统设计, 组件边界, 依赖方向 |
| **架构** | `pattern-recognition-specialist` | 设计模式, 反模式, 代码异味 |
| **数据** | `data-integrity-guardian` | 迁移安全性, 事务, 引用完整性 |
| **数据** | `data-migration-expert` | ID映射, 回滚安全 |
| **质量** | `code-simplicity-reviewer` | YAGNI, 复杂度, 可读性 |
| **质量** | `kieran-{rails,python,typescript}-reviewer` | 语言特定惯例 |
| **部署** | `deployment-verification-agent` | 部署前/后检查清单, 回滚策略 |
| **前端** | `julik-frontend-races-reviewer` | JS竞态条件, Stimulus |
| **AI适配** | `agent-native-reviewer` | AI可访问性模式 |
| **Schema** | `schema-drift-detector` | 检测PR中无关联的schema变更 |

审查结论分级：
- **P1 (Must Fix)** — 必须修复，否则不合并
- **P2 (Should Fix)** — 应该修复，强烈建议
- **P3 (Nice to Fix)** — 最好修复，锦上添花

### 2.5 `/ce:compound` — 经验复利步骤（灵魂）

**这是区别于传统AI辅助开发的核心创新。** 每次review结束后执行：

1. **捕获解决方案** — 什么有效？什么无效？什么是可复用的？
2. **元数据标签** — 按类型、语言、框架打标签，方便未来检索
3. **更新系统知识** — 将模式写入 `CLAUDE.md`，或创建新的agent
4. **验证学习效果** — 系统下次能自动捕获同类问题吗？

> **效果示例**: 第一次解决 N+1 查询需要 30 分钟研究；用 `/ce:compound` 记录后，下次只需 2 分钟。

知识存储在 `docs/solutions/` 目录，searchable by future agents。

### 2.6 Plugin 组件统计

| 组件 | 数量 | 说明 |
|------|------|------|
| Agents | 29 | 专项审查员、研究员、设计Agent、工作流Agent |
| Commands | 22 | 工作流命令 + 实用命令 |
| Skills | 20 | 架构模式、开发工具、内容工作流 |
| MCP Servers | 1 | Context7 — 100+框架文档查询 |

### 2.7 文件结构约定

```
your-project/
├── CLAUDE.md              # Agent指令、偏好、模式（最重要）
├── docs/
│   ├── brainstorms/       # /ce:brainstorm 产出
│   ├── solutions/         # /ce:compound 产出（知识库）
│   └── plans/             # /ce:plan 产出
└── todos/                 # 审查发现（按优先级/状态）
```

### 2.8 Compound Engineering 的局限

| 局限 | 说明 |
|------|------|
| 小任务过重 | 完整四步循环对快速修复是 overkill |
| Claude Code 优先 | 其他平台支持仍为实验性 |
| 学习曲线 | 80/20 比例初期感觉慢 |
| Token消耗 | 14个并行reviewer消耗显著 |
| 风格固执 | 假设你想要Every的工作流，不一定是你的 |

---

## 3. 调研：Superpowers — 强制TDD方法论

### 3.1 来源

- **项目**: [obra/superpowers](https://github.com/obra/superpowers)
- **GitHub Stars**: 140,000+
- **创建者**: Jesse Vincent @ Prime Radiant
- **定位**: \"An agentic skills framework & software development methodology that works\"
- **特点**: Claude Code 官方 marketplace 收录，支持 Claude Code / Cursor / Codex / OpenCode / Gemini CLI / GitHub Copilot CLI

### 3.2 核心哲学：四大原则

| 原则 | 含义 | 强制程度 |
|------|------|---------|
| **Test-Driven Development** | 先写测试，后写代码 | 🔴 硬性强制（违反则删除代码重来） |
| **Systematic over Ad-Hoc** | 用流程代替猜测 | 🔴 硬性强制（\"This is not negotiable\"） |
| **Complexity Reduction** | YAGNI + DRY，只写必要的代码 | 🟡 在各环节中嵌入检查 |
| **Evidence over Claims** | 不要声称成功，要证明成功 | 🔴 每个阶段都有验证门禁 |

### 3.3 强制TDD机制（核心亮点）

**Superpowers 最具价值的创新：将 TDD 从\"建议\"变成\"不可违反的硬规则\"。**

#### RED-GREEN-REFACTOR 严格执行

```
RED (写失败测试) → 验证失败(正确原因) → GREEN (写最小代码) → 验证通过 → REFACTOR → 循环
```

#### 核心铁律

> **NO PRODUCTION CODE WITHOUT A FAILING TEST FIRST**
>
> Write code before the test? **Delete it. Start over.**
> - Don't keep it as \"reference\"
> - Don't \"adapt\" it while writing tests
> - Don't look at it
> - **Delete means delete**

#### 验证门禁（非可选）

| 阶段 | 验证内容 | 必须确认 |
|------|---------|---------|
| **Verify RED** | 测试失败（不是error） | ✅ 失败原因正确（功能缺失，非拼写错误） |
| **Verify GREEN** | 测试通过 | ✅ 所有测试通过，输出干净（无警告） |
| **Verify REFACTOR** | 重构后测试仍通过 | ✅ 没有引入新行为 |

#### 驳回常见借口（Anti-Rationalization）

Superpowers 在 SKILL.md 中**预判了所有常见的\"绕过TDD\"借口**，并逐一反驳：

| 借口 | Superpowers 的回应 |
|------|-------------------|
| \"太简单不需要测试\" | Simple code breaks. Test takes 30 seconds. |
| \"我之后补测试\" | Tests passing immediately prove nothing. |
| \"补测试效果一样\" | Tests-after = \"what does this do?\" Tests-first = \"what should this do?\" |
| \"已经手动测过了\" | Ad-hoc ≠ systematic. No record, can't re-run. |
| \"删掉X小时的工作太浪费\" | Sunk cost fallacy. Keeping unverified code is technical debt. |
| \"TDD太教条，我要务实\" | \"Pragmatic\" shortcuts = debugging in production = slower. |

#### 完成前检查清单

```
□ 每个新函数/方法都有测试
□ 目睹每个测试在实现前失败
□ 每个测试因正确原因失败（功能缺失，非拼写错误）
□ 写了最小代码使测试通过
□ 所有测试通过
□ 输出干净（无错误、无警告）
□ 测试使用真实代码（非mock，除非不可避免）
□ 边界情况和错误场景已覆盖

Can't check all boxes? You skipped TDD. Start over.
```

### 3.4 完整工作流：7阶段

| 阶段 | Skill | 作用 | 质量门禁 |
|------|-------|------|---------|
| 1. 头脑风暴 | `brainstorming` | 苏格拉底式需求澄清，避免先入为主 | 设计需用户审批 |
| 2. Git隔离 | `using-git-worktrees` | 创建隔离工作分支 | 验证测试基线干净 |
| 3. 编写计划 | `writing-plans` | 任务拆解为2-5分钟粒度 | 每个任务有验证步骤 |
| 4. 子Agent开发 | `subagent-driven-development` | 每个任务派发独立subagent | **两阶段review：规格合规 + 代码质量** |
| 5. **强制TDD** | `test-driven-development` | **RED-GREEN-REFACTOR** | **违反即删除代码** |
| 6. 代码审查 | `requesting-code-review` | 任务间自动审查 | 严重问题阻断进度 |
| 7. 分支完成 | `finishing-a-development-branch` | 验证所有测试，提供合并选项 | 测试不通过则不可合并 |

### 3.5 Skills 自动触发机制

Superpowers 的 skill 不是手动调用的命令，而是**根据上下文自动激活**：

- 开始讨论新功能 → brainstorming 自动激活
- 设计批准 → using-git-worktrees 自动激活
- 实现开始 → **test-driven-development 自动激活**
- 任务完成 → requesting-code-review 自动激活
- 所有任务完成 → finishing-a-development-branch 自动激活

**关键强制语句（from SKILL.md）**：
> IF A SKILL APPLIES TO YOUR TASK, YOU DO NOT HAVE A CHOICE. YOU MUST USE IT.
> This is not negotiable. This is not optional.

### 3.6 Subagent-Driven Development

与 Compound Engineering 类似，Superpowers 也使用并行 subagent：

```
Main Agent → 创建计划
  ├── Subagent A: 基础设施设置 → 两阶段review
  ├── Subagent B: UI组件实现 → 两阶段review
  ├── Subagent C: 业务逻辑/API → 两阶段review
  └── Subagent D: 测试与验证 → 两阶段review
```

**两阶段审查**：
1. **Spec Compliance Review** — 代码是否符合计划规格？是否多加了东西（YAGNI）？
2. **Code Quality Review** — 代码质量、安全、性能、可维护性

### 3.7 Superpowers 的局限

| 局限 | 说明 |
|------|------|
| 小任务过重 | 5分钟内的任务使用 Superpowers 是 overkill |
| 主要面向 Claude Code | 虽然支持多平台，但 Claude Code 是最佳体验 |
| 学习曲线 | 初次使用会觉得流程\"太慢\" |
| 代码删除争议 | \"先写代码再删\"对人类开发者心理冲击大（但AI不受影响） |
| TDD例外需人工批准 | 对\"抛弃型原型\"等场景需要人类手动豁免 |

### 3.8 Superpowers vs Compound Engineering 对比

| 维度 | Superpowers | Compound Engineering |
|------|------------|---------------------|
| **核心理念** | 强制TDD + 系统化流程 | 知识复利 + 多维审查 |
| **质量保证方式** | 编码前（测试先行） | 编码后（审查先行） |
| **审查机制** | 两阶段（规格合规+代码质量） | 15个专项reviewer并行 |
| **知识沉淀** | ❌ 无显式机制 | ✅ `/ce:compound` → `docs/solutions/` |
| **TDD强制** | ✅ 核心铁律 | ❌ 无显式强制 |
| **Agent架构** | Subagent per task | Subagent per review dimension |
| **GitHub Stars** | 140k+ | 9.3k+ |
| **适用场景** | 功能开发、Bug修复 | 代码审查、质量改进 |
| **强制程度** | 极高（\"not negotiable\"） | 中等（工作流建议） |

**关键洞察**: Superpowers 和 Compound Engineering **互补而非竞争**。Superpowers 解决的是\"编码前如何保证质量\"（测试先行），Compound Engineering 解决的是\"编码后如何保证质量并积累经验\"（多维审查+知识沉淀）。

---


## 4. 调研：Harness Engineering — 验证驱动的大规模AI工程化

### 4.1 什么是 Harness Engineering？

**Harness（安全带/挽具）** 是包裹 AI 模型并管理其完整生命周期的基础设施层。模型生成文本，Harness 决定模型能看到什么、能做什么、什么时候该停、出了错怎么办。

> **"The model is commodity. The harness is moat."**
> — 业界共识

> **"A model without a harness is a demo. A model with a harness is a product."**
> — Phil Schmid, Hugging Face（比喻：模型是 CPU，Harness 是操作系统）

**2026年标志性的认知转变**：从"选什么模型"变成了"如何搭建Harness"。同一个模型，Harness质量不同，任务完成率可以从60%跳到98%。

### 4.2 Harness 的六大核心组件

| # | 组件 | 作用 | 与QA的关系 |
|---|------|------|-----------|
| 1 | **Context Engineering** | 管理模型在每一步看到什么信息 | QA需要向Dev提供精确的错误上下文 |
| 2 | **Tool Orchestration** | 管理工具选择、参数验证、执行沙箱 | QA本身就是Dev的一个"工具" |
| 3 | **State & Memory** | 检查点-恢复、跨会话记忆 | QA需要记忆历史缺陷模式 |
| 4 | **Verification & Safety** | **输出验证环** — 代码通过验证才能提交 | **这是QA的核心职责** |
| 5 | **Human-in-the-Loop** | 高风险操作的人工审批门禁 | QA报告是人工审批的依据 |
| 6 | **Lifecycle Management** | 健康检查、资源限制、优雅关闭、崩溃恢复 | QA监控Agent运行状态 |

### 4.3 Harness-First 工程方法（Datadog 实践）

Datadog 在2025-2026年间提出并实践了 **"Harness-First Engineering"**，核心理念：

> **不读每一行AI生成的代码，而是投资自动化检查——在几秒钟内高置信度地判断代码是否正确。**

#### 验证金字塔（从快到慢、从理解到实证）

| 层级 | 工具 | 耗时 | 置信度 | 作用 |
|------|------|------|--------|------|
| **符号级** | TLA+ 规范 | ~2分钟阅读 | 理解层面 | 定义系统不变量 |
| **主要** | DST（确定性模拟测试） | ~5秒 | **高** | **主力验证层** |
| **穷举** | Model Checking (Stateright) | 30-60秒 | 证明级 | 升级验证强度 |
| **有界** | Bounded Verification (Kani) | ~60秒 | 有界证明 | 数学保证 |
| **实证** | 遥测 + 基准测试 | 秒-分钟 | **地面真相** | 真实环境验证 |

#### DST（确定性模拟测试）— 核心验证引擎

由 FoundationDB 和 TigerBeetle 推广：
- **抽象物理时间**，使执行确定性
- **合成故障注入**（网络、磁盘、节点级）
- 每次运行约5秒，使用实际生产代码
- **可重现**：确定性种子使失败100%可重现

**案例**: DST捕获了一个WAL bug — 内存截断在磁盘同步之前完成。注入的磁盘故障导致段永远不会重试，造成数据丢失。单元测试找不到，Code Review可能漏过，DST在几秒钟内确定性地捕获了它。

#### 关键实践：Contracts Before Code

- 在写代码之前，先描述核心不变量
- Agent不允许"发明"系统语义（什么是一致的？什么是持久化的？崩溃时边界会发生什么？）
- 显式不变量将每次Agent迭代转化为**客观的通过/失败决策**，而非主观判断

### 4.4 LangChain Harness 工程实践

LangChain 通过 Harness 工程将编码Agent从 Terminal Bench 2.0 的 Top 30 提升到 Top 5（52.8% → 66.5%），**只改了Harness，模型未变**。

#### 核心发现：Build & Self-Verify

> 今天的模型是卓越的自改进机器，但它们没有自然倾向进入"构建-验证"循环。

最常见的失败模式：Agent写了代码 → 重新读自己的代码 → 确认"看起来OK" → 停止。**测试是关键**——它既测试整体正确性，又给Agent提供优化的信号。

**解决方案：Plan → Build → Verify → Fix 循环**
1. **Plan & Discovery**: 读任务、扫描代码库、建立初始计划（包含验证策略）
2. **Build**: 实现计划，构建测试（如不存在），测试快乐路径和边界情况
3. **Verify**: 运行测试，阅读完整输出，**与原始规格对比**（不是与自己的代码对比）
4. **Fix**: 分析错误，回顾原始规格，修复问题

#### Harness 改进的关键"旋钮"

| 改进 | 效果 | 说明 |
|------|------|------|
| **PreCompletionChecklist** | +显著 | Agent退出前强制提醒运行验证 |
| **Context注入** | +显著 | 注入目录结构、可用工具、编码最佳实践 |
| **Self-Verification提示** | +显著 | 激进地要求Agent验证自己的工作 |
| **Trace分析Skill** | +持续改进 | 自动分析失败Trace，反馈改进Harness |
| **Deterministic重试策略** | +稳定性 | 盲目重试有害，结构化重试有效 |

### 4.5 Anthropic 的长运行 Agent Harness 方法

Anthropic 工程团队发布的 [Effective Harnesses for Long-Running Agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) 解决了最难的Agent基础设施问题：**Context Rot（上下文腐烂）**。

#### 双Agent模式对抗Context Rot

- **Initiator Agent**: 负责高层规划和目标维护
- **Worker Agent**: 负责具体任务执行

Initiator定期将目标重新注入Worker的上下文，防止Worker偏离原始目标。

#### 关键模式

| 模式 | 说明 |
|------|------|
| **Progress File** | Agent每步更新 `claude-progress.txt`，下次会话可从检查点恢复 |
| **Context Budgeting** | 主动管理上下文窗口——保留、摘要化、丢弃 |
| **Tool Scope per Phase** | 不同阶段暴露不同工具集（规划阶段不需要写文件权限） |

### 4.6 Harness 对 QA 角色的启示：三个核心验证维度

基于以上调研，ck 提出的 QA 三个验证维度精准对应了 Harness 思想的三个层面：

#### （1）浏览器验证 — "用户视角"验证

**Harness 对应**: Empirical / 遥测验证层

- **需求**: QA Agent 需要能够接浏览器，截图，点页面，模拟用户操作
- **技术方案**: Playwright / Browser-Use / OpenClaw 内置 browser 工具
- **验证内容**:
  - 页面渲染正确性（截图对比）
  - 用户操作流程（点击、输入、导航）
  - 跨浏览器/响应式兼容性
  - 视觉回归（前后截图 diff）
- **与Harness的关系**: 这是最上层的实证验证——代码"应该能跑"和"用户实际能正常使用"之间有巨大鸿沟

#### （2）日志与指标验证 — "系统视角"验证

**Harness 对应**: 遥测 + DST 验证层

- **需求**: QA Agent 能查日志、查监控、分析运行时行为
- **技术方案**: `exec` 查日志 / 对接 Prometheus/Grafana / 解析应用日志
- **验证内容**:
  - 错误日志分析（有无未处理异常）
  - 性能指标（延迟、内存、CPU）
  - 业务指标（请求成功率、数据一致性）
  - 安全指标（异常访问模式）
- **与Harness的关系**: Datadog的实践证明，**遥测验证是将Agent输出接入真实系统的关键环节**。redis-rust就是通过遥测发现内存使用异常（8x超标）并自动优化到87%缩减的

#### （3）隔离沙箱 — "环境视角"验证

**Harness 对应**: 整个Harness架构的基础

- **需求**: 每个验证任务在独立环境运行，互不影响
- **技术方案**: Docker容器 / 微VM / Git Worktree / OpenClaw sandbox
- **验证内容**:
  - 任务间完全隔离（端口、文件系统、进程）
  - 可重现环境（相同种子 → 相同结果）
  - 安全边界（Agent不能访问宿主机敏感资源）
  - 快速创建/销毁（秒级启停）
- **与Harness的关系**: OpenAI Codex团队、Claude Code、alibaba/OpenSandbox都在使用沙箱隔离。**没有沙箱，Agent的验证结果不可信**

### 4.7 验证报告规范（ck定义的两项核心要求）

ck 明确指出验证报告必须满足两个要求，这与Harness的Verification Loop完全对齐：

#### 要求1：不只是报错，还要带修复建议反馈给Code Agent

```
传统QA报告:                    Harness-Style QA报告:
{"error": "端口冲突"}      →    {
                                 "error": "端口冲突",
                                 "root_cause": "dev_server.py:42 硬编码8080",
                                 "fix_suggestion": {
                                   "file": "dev_server.py",
                                   "line": 42,
                                   "change": "port = int(os.environ.get('PORT', 8080))",
                                   "reason": "改为环境变量注入，避免冲突"
                                 },
                                 "auto_fix": true,
                                 "confidence": 0.95
                               }
```

**这与Harness的核心理念一致**：验证不只是发现问题，更要形成**闭环反馈** — Agent生成代码，Harness验证，如果出错，反馈更新Harness，Agent重试。

#### 要求2：作为用户验收的通过标准

验证报告必须包含**验收判定**：

```json
{
  "acceptance": {
    "verdict": "CONDITIONAL_PASS",
    "criteria": [
      { "name": "功能完整性", "status": "PASS", "evidence": "全部TC通过" },
      { "name": "性能基准", "status": "PASS", "evidence": "P99延迟<200ms" },
      { "name": "浏览器兼容", "status": "FAIL", "evidence": "Safari截图见附件" },
      { "name": "日志无异常", "status": "PASS", "evidence": "30min无ERROR级别日志" }
    ],
    "blockers": ["Safari兼容性问题"],
    "recommendation": "修复Safari兼容后可验收"
  }
}
```

### 4.8 三大调研思想的对齐总结

| 维度 | Compound Engineering | Superpowers | Harness Engineering |
|------|---------------------|------------|---------------------|
| **核心理念** | 知识复利 | 强制TDD | 验证驱动 |
| **质量时机** | 编码后（审查） | 编码前（测试） | **全生命周期**（验证环） |
| **验证方式** | 15个reviewer并行 | RED-GREEN-REFACTOR门禁 | 验证金字塔（DST+遥测+形式化） |
| **反馈机制** | `/ce:compound` 沉淀知识 | 删除代码重来 | **闭环反馈：验证→修复→重试** |
| **环境控制** | Worktree隔离 | Worktree+检查点 | **沙箱+可重现+遥测** |
| **Agent角色** | 审查维度多Agent | 开发+审查双Agent | 双Agent（Initiator+Worker） |
| **与人类的关系** | 人类审批门禁 | 人类批准TDD例外 | 人类定义不变量+审批高风险 |

**三者融合后的完整QA愿景**：

```
┌─────────────────────────────────────────────────────────────────┐
│                     QA Agent (Harness-Style)                     │
│                                                                   │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │  浏览器    │  │  日志/监控    │  │  沙箱环境    │  ← 三大验证维度│
│  │  验证     │  │  验证       │  │  (隔离)      │               │
│  └────┬─────┘  └──────┬───────┘  └──────┬───────┘               │
│       │               │                 │                       │
│       └───────────────┼─────────────────┘                       │
│                       ▼                                          │
│              ┌─────────────────┐                                  │
│              │   验证报告       │                                  │
│              │  (带修复建议)    │ ──→ 反馈给Dev Agent               │
│              │  (验收判定)      │ ──→ 反馈给PM/人类                 │
│              └────────┬────────┘                                  │
│                       │                                          │
│  ┌────────────────────▼───────────────────┐                      │
│  │         知识沉淀 (Compound)             │                      │
│  │    docs/solutions/ + docs/learnings/   │                      │
│  └────────────────────────────────────────┘                      │
└─────────────────────────────────────────────────────────────────┘
```

---
## 5. 现状分析：virtual-rnd-team QA Agent (v4.0)

### 5.1 当前 QA Agent 架构

**角色定位**: devops-agent 的一个\"模式\"（非独立Agent）
**核心能力**: 测试设计、自动化验证、语义缺陷报告

### 5.2 当前工作流

```
Dev完成编码 → QA验证（单维度）→ qa_report.md → PM审核 → promote
```

### 5.3 现有QA能力清单

| 能力 | 状态 | 说明 |
|------|------|------|
| 测试用例设计 | ✅ | 基于 PRD 生成 test_plan.md |
| 代码验证 | ✅ | 运行测试，输出 defect_report.json |
| 语义缺陷报告 | ✅ | 定位到文件+行号+原因 |
| 迭代循环 | ✅ | 支持 dev-loop 反复验证 |
| E2E沙盒验证 | ✅ | 隔离环境验收测试 |
| 安全审查 | ❌ | 无 |
| 性能审查 | ❌ | 无 |
| 架构审查 | ❌ | 无 |
| 代码质量审查 | ❌ | 无 |
| 知识沉淀 | ❌ | 无 |
| 历史方案检索 | ❌ | 无 |
| TDD强制执行 | ❌ | 无（测试设计在编码前，但无强制机制） |

### 5.4 核心差距总结

| 维度 | 当前状态 | Superpowers + CE 组合标准 | 差距等级 |
|------|---------|--------------------------|---------|
| **角色独立性** | devops-agent的模式 | 独立Agent体系 | 🔴 高 |
| **审查维度** | 单一（功能验证） | 多维度并行审查 | 🔴 高 |
| **TDD强制** | ❌ 无机制 | RED-GREEN-REFACTOR 硬门禁 | 🔴 高 |
| **知识复用** | ❌ 无机制 | `docs/solutions/` + 自动检索 | 🔴 高 |
| **与编码的交互** | 编码完成后才开始 | 编码前TDD + 编码后审查 | 🔴 高 |
| **反馈深度** | JSON（文件+行号） | 语义分级 + 修复建议 + 模式捕获 | 🟡 中 |
| **审查并行度** | 串行单Agent | 多Agent并行 | 🟡 中 |

---

## 6. 改进方案设计（讨论中）

### 方案 A：轻量级 — QA Agent 独立化 + 多维度审查

**核心思路**: 一个独立QA Agent内部按维度串行审查

**改动范围**:
1. QA Agent 从 devops-agent 独立出来
2. SKILL.md 中引入6个审查维度的 checklist
3. QA Agent 串行执行各维度审查，汇总输出

**优点**: 改动最小，与现有SOP兼容
**缺点**: 串行审查，无并行优势；本质还是单Agent思维

### 方案 B：中等 — QA Agent 独立 + Review Panel 子Agent并行

**核心思路**: QA Agent 作为编排者，spawn 多个专项reviewer sub-agent 并行审查

**架构**:
```
PM → spawn QA Agent (Orchestrator)
         ├── spawn security-reviewer
         ├── spawn performance-reviewer  
         ├── spawn architecture-reviewer
         ├── spawn code-quality-reviewer
         ├── spawn data-integrity-reviewer
         └── spawn traceability-reviewer
         ↓ (汇总)
    qa_report.md (多维度综合报告)
```

**优点**: 真正的并行审查；可扩展新维度；审查质量显著提升
**缺点**: Token消耗增加；需管理 sub-agent 生命周期

### 方案 C：完整 — 引入 Compound 步骤 + 知识沉淀闭环

**核心思路**: 方案B + 经验复利机制

**在方案B基础上增加**:
1. **`docs/solutions/` 知识库** — 每次 review 后沉淀解决方案
2. **历史方案检索** — QA 审查前先搜索知识库，避免重复踩坑
3. **知识积累反馈环** — SA 设计阶段可引用历史 learnings
4. **质量趋势追踪** — `docs/metrics/quality_trend.json`

**闭环图**:
```
                    ┌─────────────────────────┐
                    │    docs/solutions/      │
                    │  (知识库 - 持续积累)      │
                    └───────▲─────────▲───────┘
                            │         │
              查询历史方案    │         │  沉淀新方案
                            │         │
    Plan ──→ Work ──→ Review ──→ Compound ──→ Repeat
                        ↑                    
                   多Agent并行审查           
```

**优点**: 真正的\"经验复利\"；质量随时间提升而非衰减
**缺点**: 改动最大；需新增文件结构约定

### 方案 D（新增）：融合方案 — Superpowers TDD + Compound Review

**核心思路**: 将 Superpowers 的强制TDD与 Compound Engineering 的多维审查+知识沉淀**完全融合**

**完整质量闭环**:
```
    ┌──────────────────────────────────────────────────┐
    │                                                  │
    │  TDD (编码前)     Dev编码      Review (编码后)     │
    │  ──────────→  ──────────→  ──────────→           │
    │  测试先行       最小实现      多Agent并行审查        │
    │                              │                   │
    │                              ▼                   │
    │                         Compound                │
    │                        经验沉淀                   │
    │                              │                   │
    │                              ▼                   │
    │                    docs/solutions/               │
    │                     知识库查询 ←────────────┐     │
    │                         │               │     │
    └─────────────────────────┘               │     │
              ▲                               │     │
              │                               │     │
              └───────────────────────────────┘     │
                    下一次开发的输入                    │
    └──────────────────────────────────────────────────┘
```

**核心改造点**:
1. **Dev Agent 集成强制TDD** — 借鉴 Superpowers，Dev 必须先写失败测试，再写最小代码
2. **QA Agent 集成多维审查** — 借鉴 Compound Engineering，QA 作为 orchestrator 并行审查
3. **全流程知识沉淀** — 借鉴 Compound Engineering，review 后自动沉淀到 `docs/solutions/`
4. **Dev-QA 双重保障** — TDD 保证编码质量，Review 保证系统质量

**Dev Agent 改造（借鉴 Superpowers）**:
- 任务执行时，**必须**先输出测试代码 → 运行测试确认失败 → 再输出实现代码 → 运行测试确认通过
- 如果 QA 检测到 Dev 未遵守 TDD，QA 有权拒绝审查并打回
- 支持 TDD 例外声明（抛弃型原型等），但需 PM 批准

**QA Agent 改造（借鉴 Compound Engineering）**:
- 独立 Agent，不再复用 devops-agent
- 作为 Orchestrator spawn 多个专项 reviewer sub-agent
- 审查维度可配置（项目级配置）
- 审查结果 P1/P2/P3 分级

**知识库改造（借鉴两者）**:
- `docs/solutions/` — 存储已验证的解决方案（来自 Compound）
- `docs/learnings/` — 存储 TDD 过程中发现的边界情况和陷阱（来自 Superpowers）
- 审查前自动检索相关知识，提升审查精准度

### 方案对比

| 维度 | 方案A | 方案B | 方案C | 方案D（融合） |
|------|-------|-------|-------|-------------|
| 改动量 | 小 | 中 | 大 | 大 |
| 审查质量 | 低 | 高 | 高 | 极高 |
| TDD强制 | ❌ | ❌ | ❌ | ✅ |
| 并行度 | 无 | ✅ | ✅ | ✅ |
| 知识复用 | ❌ | ❌ | ✅ | ✅ |
| Token消耗 | 低 | 中 | 中高 | 高 |
| 长期价值 | 低 | 中 | 高 | 极高 |
| Dev改造 | 无 | 无 | 无 | ✅ |

---

## 7. 待决策项

> ⚠️ 以下问题待与 ck 讨论，讨论结果将更新到本文档

| # | 决策点 | 选项 | 状态 |
|---|--------|------|------|
| 1 | 审查维度优先级 | 全部6个 / 先上3-4个核心维度 / 自定义 | ✅ 已决策 |
| 2 | 并行 vs 串行 | sub-agent并行（吃Token但效果好）/ 单Agent串行（省Token但效果一般） | ✅ 已有补充结论（维度完备性>并发度，具体执行方式待定） |
| 3 | 知识沉淀机制 | `docs/solutions/` 目录 / 其他方案 | ✅ 已决策：A+B 混合（`docs/solutions/` + 精简摘要） |
| 4 | 改造范围 | 针对特定项目 / 作为virtual-rnd-team框架通用能力升级 | ✅ 已决策 |
| 5 | 方案选择 | A / B / C / D（融合） / 混合 | ✅ 已决策：选D（融合方案） |
| 6 | 是否引入强制TDD | Superpowers的"先测试后编码"机制 / 不引入 / 部分引入 | ✅ 已决策：引入，由QA监督执行 |
| 7 | TDD与QA的关系 | TDD归Dev执行，QA只做审查 / TDD由QA强制执行 / 双重保障 | ✅ 已决策：QA监督TDD执行，有权质疑流程 |
| 8 | QA验证维度 | 浏览器+日志+沙箱（ck提议三维度）/ 其他组合 | ✅ 已决策：4静态维度锁定，运行时维度Phase 1先支持Python B/S |
| 9 | 验证报告规范 | 必须带修复建议 / 必须作为验收标准 / 格式定义 | ✅ 已有补充结论（checklist穷举+证据责任+红蓝对抗） |
| 10 | 沙箱方案 | Docker / 微VM / Git Worktree / 现有OpenClaw sandbox | ✅ 已决策：按场景组合（静态用sandbox，Python运行时用uv优先） |

---

## 8. 研讨记录

> 每次与 ck 的讨论中有价值的内容将追加在此节

### 2026-04-10 研讨 #1

**议题**: 痛点定义 + Compound Engineering 调研 + 初步方案设计

**要点**:
- 确认了核心痛点：AI编码的\"快速产出掩盖质量债务\"问题
- 完成了 Compound Engineering 插件的完整调研
- 提出了三个层次的改造方案（A/B/C）
- 初步倾向：方案B为近期目标，方案C为演进方向
- 提出了5个待决策项

- **待决策项 #2 补充**: 并行 vs 串行，ck 认为审查维度完备性 > 审查并发度

**待续**: ck 将继续就决策项逐一研讨

### 2026-04-10 研讨 #2

**议题**: Superpowers 项目调研 + 强制TDD机制分析

**要点**:
- 完成了 Superpowers (obra/superpowers, 140k+ stars) 的完整调研
- 提炼了 Superpowers 的四大核心原则：强制TDD、系统化流程、复杂度控制、证据优先
- 深入分析了 TDD 强制执行机制：RED-GREEN-REFACTOR 硬门禁 + 违反即删除 + 反借口清单
- 对比了 Superpowers vs Compound Engineering：**两者互补而非竞争**
  - Superpowers 解决\"编码前如何保证质量\"（测试先行）
  - Compound Engineering 解决\"编码后如何保证质量并积累经验\"（多维审查+知识沉淀）
- 新增方案D（融合方案）— 将两者的优势完全结合
- 新增待决策项 #6（是否引入强制TDD）和 #7（TDD与QA的关系）

**初步洞察**: 如果将 Superpowers 的强制TDD与 Compound Engineering 的多维审查结合，可能形成完整的质量保障闭环：
```
TDD (编码前) → Dev编码 → Multi-Agent Review (编码后) → Compound (经验沉淀)
```

### 2026-04-10 研讨 #3

**议题**: Harness Engineering 调研 + QA三大验证维度 + 验证报告规范

**要点**:
- 完成了 Harness Engineering 的全面调研（Datadog、LangChain、Anthropic、OpenAI）
- 提炼了 Harness 的六大核心组件，其中 "Verification & Safety" 是QA的核心职责
- Datadog的 Harness-First 实践：验证金字塔（TLA+ → DST → Model Checking → 遥测），DST是主力验证层
- LangChain 的实践：只改Harness不改模型，任务完成率从52.8%提升到66.5%；Build & Self-Verify 是关键
- Anthropic 的双Agent模式对抗 Context Rot：Initiator Agent + Worker Agent
- ck 明确提出 QA 三大验证维度：(1) 浏览器验证 (2) 日志/监控验证 (3) 隔离沙箱
- ck 明确验证报告两项核心要求：不只是报错要带修复建议、作为用户验收通过标准
- 三大调研思想（CE + Superpowers + Harness）的对齐总结完成
- 新增待决策项 #8-10

**关键洞察**:
- Harness Engineering 的"闭环反馈"思想与ck的"验证报告带修复建议反馈给Code Agent"完全对齐
- DST（确定性模拟测试）的思想可以借鉴到QA沙箱验证中
- 三大调研思想互补性确认：CE解决"经验复用"，Superpowers解决"编码纪律"，Harness解决"全生命周期验证"

### 2026-04-10 研讨 #4（逐项决策）

#### 决策 #4：改造范围
- **结论**: 优先 QA Agent 级改造，框架级改动作为备选方案
- **背景**: virtual-rnd-team 是团队协作项目，ck 主要负责 QA 的升级和优化
- **本次动手改**: `qa-agent/SKILL.md` — QA Agent 的核心能力升级
- **本次不动但记录方案**: PM 的编排逻辑（spawn QA 的方式）、Dev Agent 的 SKILL.md（TDD 流程）、SOP 流程调整
- **后续计划**: 框架级备选方案记录在本文档中，等团队研讨后再推进

#### 决策 #2补充 + 审查维度穷举原则
- **维度粒度**: **细粒度** — 每个检查项都要有独立结论，不用大类敷衍
- **维度来源**: **SA 动态生成 + PRD 预埋** — BA 在 PRD 中预埋关键质量属性（性能要求、安全要求等），SA 在 baseline 阶段根据项目特点 + PRD 质量属性生成细粒度审查清单
- **审查维度穷举原则**: CR/QA 报告模板必须列出所有预定义维度，每个维度必须有独立审查结论（PASS/FAIL/WARN + 说明），缺失任何维度视为不完整，PM 不得放行
- **约束机制**: 报告模板采用 checklist 格式，agent 必须逐维度填写，从输出格式上杜绝偷工减料

#### 对抗性审查机制（Code Agent vs QA Agent）
- **核心定位**: Code Agent 和 QA Agent 作为对立协作角色（红蓝对抗模式）
  - Code Agent：实现功能，追求 PASS
  - QA Agent：目标是**尽可能挑出 Code Agent 的毛病**，有理有据
- **证明责任**: 每个维度的结论必须附带具体证据（引用代码位置、测试用例名、文档段落）
- **信息隔离**: Code Agent 不应看到 SA 生成的审查清单（避免应试式编码）；QA 不应看到 Code Agent 的自述（避免锚定偏差）；两边 prompt 由 PM 独立注入
- **QA 审查策略**: 先黑盒（只看 PRD + 公开接口，模拟真实用户）→ 再白盒（看源代码，找逻辑漏洞、边界条件、防御性编码缺陷）
- **对抗循环上限**: QA挑毛病 → Code修 → QA复检，设置合理上限；超过上限由 PM 裁定或询问用户

#### 决策 #1：审查维度优先级
- **结论**: Phase 1 上4个核心维度，Phase 2 扩展
  - **Phase 1**: 功能正确性、代码质量、安全性、架构合规
  - **Phase 2**: 性能验证、需求追溯
- **关键要求**: 每个维度的具体检查清单必须从三大调研成果中提取最佳实践（CE的15个reviewer定义、Superpowers的TDD验证规则、Harness的验证金字塔），不自行编造

### 2026-04-10 研讨 #5

**议题**: 审查维度穷举原则 + 对抗性审查机制 + 审查策略细化

**要点**:
- **维度完备性 > 并发度**: 不管串行还是并行，关键在于每个维度都有审查结论
- **维度粒度**: 细粒度，不用大类敷衍
- **维度来源**: SA baseline 阶段动态生成 + BA 在 PRD 中预埋质量属性
- **红蓝对抗**: Code Agent（实现者）vs QA Agent（挑刺者），QA 有理有据地挑毛病
- **证明责任**: 每个维度结论必须附带具体证据（代码位置、测试用例、文档段落）
- **信息隔离**: 考试出题和考生隔离原则，两边由 PM 独立注入信息
- **黑盒→白盒分层**: QA 先黑盒扫（模拟用户）→ 再白盒深挖（看源码找深层问题）
- **对抗循环收敛**: 设置合理上限，超过上限 PM 裁定或询问用户

### 2026-04-10 研讨 #6

**议题**: TDD 定位 + 方案选择终决

**要点**:
- **方案选择: 选D（融合方案）** — Superpowers TDD + Compound 多维审查 + 知识沉淀完整融合
  - 方案 A（轻量单Agent串行）出局：和对抗性审查矛盾
  - 方案 B/C 的核心区别在于 TDD 和知识沉淀，选D一步到位
- **TDD 定位: QA 监督执行（对抗性延伸）**
  - TDD 是 Code Agent 的自我约束，但 QA 有权在白盒阶段质疑流程
  - QA 不光挑功能毛病，也挑流程毛病
  - 检测信号：测试和实现时间戳相同、测试只覆盖 happy path → 打回

**决策全景更新**:
- #5 方案选择 → ✅ D（融合）
- #6 是否引入TDD → ✅ 引入，QA监督
- #7 TDD与QA关系 → ✅ QA监督执行，有权质疑流程

### 2026-04-11 研讨 #7

**议题**: 四项机制设计细节确认

#### (1) 对抗性审查的具体机制
- **QA 如何获取代码**: 直接读 `.staging/` 目录（staging 是唯一真相源），不依赖 Code Agent 传递，避免信息被"过滤"
- **QA 是否能看到 CR 报告**: **延迟可见** — QA 先独立审代码，出完 QA 报告后再看 CR 报告，避免锚定效应
  - CR 报告侧重**架构/规范层**，QA 侧重**功能/边界层**，先盲审再交叉对照能最大化发现率
- **信息流**:
```
Code Agent 产出代码 → .staging/
                         ├──→ SA 做 CR（架构视角）
                         └──→ QA 做 QA（功能视角，独立于 CR）
                                   ↓
                              QA 出完报告后可看 CR 报告
                                   ↓
                              合并两份报告，交 PM 裁决
```

#### (2) 维度清单的标准化格式
- SA 在 baseline 阶段输出 checklist，格式如下：
  - CR Dimensions（SA 生成）：架构一致性、接口规范匹配、代码风格、安全风险、性能考量、可维护性，每项标注 MUST/SHOULD
  - QA Dimensions（SA + PRD 联合生成）：功能覆盖、边界条件、错误处理、回归测试、性能测试，每项标注 Source（PRD/SA）和 Weight（MUST/SHOULD）
- **规则**: 每个维度一份 checklist，CR/QA 必须逐项填写，缺项 = 报告不完整

#### (3) Code Agent 自检报告
- **结论: 不需要**
- 理由:
  1. 既当运动员又当裁判，自检容易流于形式（"我检查过了没问题"）
  2. 资源浪费：多生成一份报告，token 成本翻倍，但信息增量低
  3. **红蓝对抗**本身就是要靠外部视角来发现问题，自检会削弱对抗性
- Code Agent 只需要确保代码能编译/通过基本 lint，剩余质量把控全部交给 CR + QA

#### (4) 修复→复检循环上限
- **结论: 最多 2 轮修复循环**
```
Round 1: Code Agent 修复 → QA 复检
Round 2: 如果仍有 FAIL → Code Agent 再次修复 → QA 最终复检
Round 3: 仍有 FAIL → PM 介入裁决（是规格问题还是实现问题）
```
- 理由:
  - 第 1 轮通常能解决 80% 的问题（典型的 bug）
  - 第 2 轮处理遗漏和引入的回归
  - 第 3 轮再修下去边际收益递减，大概率是需求模糊或架构设计本身的矛盾，需要人拍板
  - **无限循环是最大的 token 黑洞**

#### 新增待讨论项
- [ ] SHOULD 类维度未通过时，PM 的裁决标准是什么？（警告放行 vs 阻断）
- [ ] SA 生成 checklist 的 prompt 模板是否需要标准化？（避免不同 SA 产出质量差异过大）
- [ ] 是否需要给 QA Agent 配备自动化的静态分析工具（如 eslint、cargo clippy）辅助证据收集？
- [ ] 增量开发场景下，baseline checklist 是否需要每次迭代更新？
- [ ] Meta-QA：谁来审查 QA Agent 自身的工作质量？
- [ ] 回归测试自动化策略：影响范围推断 + 回归套件维护
- [ ] Token 成本控制：审查分级（S/M/L）+ 预算上限 + 降级策略
- [ ] PR-Agent 的 PR Compression 策略是否可借鉴？
- [ ] 变异测试（Mutahunter）是否纳入 QA 工具链？
- [ ] SWE-Bench/SWE-EVO 评估方法是否用于度量 QA Agent 有效性？
- [ ] 研讨 #4 和 #5 内容合并去重

---

## 9. 参考资料

### Compound Engineering
- [EveryInc/compound-engineering-plugin (GitHub)](https://github.com/EveryInc/compound-engineering-plugin)
- [Compound Engineering Plugin 官方文档 (Mintlify)](https://www.mintlify.com/EveryInc/compound-engineering-plugin/plugin/overview)
- [Compound Engineering Plugin 研究分析 (Ry Walker)](https://rywalker.com/research/compound-engineering-plugin)
- [Agent Patterns: Compound Engineering Workflow](https://www.agentpatterns.ai/workflows/compound-engineering/)
- [Every: Compound Engineering Guide](https://every.to/guides/compound-engineering)
- [Every: How Every Codes With Agents](https://every.to/chain-of-thought/compound-engineering-how-every-codes-with-agents)

### Superpowers
- [obra/superpowers (GitHub)](https://github.com/obra/superpowers)
- [Superpowers 官方文档 (Mintlify)](https://www.mintlify.com/obra/superpowers)
- [Superpowers TDD SKILL.md 源码](https://github.com/obra/superpowers/blob/main/skills/test-driven-development/SKILL.md)
- [Superpowers 完整指南 (Pasquale Pillitteri)](https://pasqualepillitteri.it/en/news/215/superpowers-claude-code-complete-guide)
- [Superpowers 教程 (BetterStack)](https://betterstack.com/community/guides/ai/superpowers-framework/)
- [Superpowers 教程 (Namiru.ai)](https://namiru.ai/blog/superpowers-plugin-for-claude-code-the-complete-tutorial)
- [Superpowers: Agentic Skills Framework (PyShine)](https://pyshine.com/Superpowers-Agentic-Skills-Framework/)

### Harness Engineering
- [Datadog: Closing the verification loop — Harness-first agents](https://www.datadoghq.com/blog/ai/harness-first-agents/)
- [The Complete Guide to Agent Harness](https://harness-engineering.ai/blog/agent-harness-complete-guide/)
- [LangChain: Improving Deep Agents with Harness Engineering](https://blog.langchain.com/improving-deep-agents-with-harness-engineering/)
- [Anthropic: Effective Harnesses for Long-Running Agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- [OpenAI: Harness Engineering (Codex)](https://openai.com/index/harness-engineering/)
- [AI Agent Sandbox Guide (Firecrawl)](https://www.firecrawl.dev/blog/ai-agent-sandbox)
- [alibaba/OpenSandbox (GitHub)](https://github.com/alibaba/OpenSandbox)
- [MCP for Testing: Connect AI Agents to QA (Shiplight)](https://www.shiplight.ai/blog/mcp-for-testing)
- [ReplicantX — AI Agent Testing Harness](https://replicantx.org/)
- [Everything I Learned About Harness Engineering (Escape.tech)](https://escape.tech/blog/everything-i-learned-about-harness-engineering-and-ai-factories-in-san-francisco-april-2026/)

### PR-Agent (Qodo/CodiumAI)
- [qodo-ai/pr-agent (GitHub, 18k+ stars)](https://github.com/qodo-ai/pr-agent)
- [PR-Agent 官方文档](https://qodo-merge-docs.qodo.ai/)
- [Qodo: A Multi-Agent Code Platform to Write, Test and Review Code (TheNewStack)](https://thenewstack.io/qodo-a-multi-agent-code-platform-to-write-test-and-review-code/)
- [How Qodo PR-Agent Smartly Compresses and Reviews Large Code Changes](https://thamizhelango.medium.com/how-qodo-pr-agent-smartly-compresses-and-reviews-large-code-changes-72db8898f622)

### CodeMender (Google DeepMind)
- [Introducing CodeMender: an AI agent for code security (DeepMind Blog)](https://deepmind.google/blog/introducing-codemender-an-ai-agent-for-code-security/)

### AI Coding Agent Evaluation
- [SWE-bench Leaderboard](https://www.swebench.com/)
- [SWE-EVO: Benchmarking Coding Agents in Long-Horizon Software Evolution (arXiv)](https://arxiv.org/pdf/2512.18470)
- [AI Coding Benchmarks 2026 (morphllm)](https://www.morphllm.com/ai-coding-benchmarks-2026)

### Mutation Testing
- [Mutahunter: LLM-Enhanced Mutation Testing (Code Integrity Engineering)](https://medium.com/codeintegrity-engineering/transforming-qa-mutahunter-and-the-power-of-llm-enhanced-mutation-testing-18c1ea19add8)

### AI Security Testing
- [Strix: Open-Source AI Agent for Security Testing (freeCodeCamp)](https://www.freecodecamp.org/news/how-to-use-strix-the-open-source-ai-agent-for-security-testing/)

---

## 10. 调研：PR-Agent — 生产级多维度审查实现（2026-04-11）

### 10.1 来源

- **项目**: [qodo-ai/pr-agent](https://github.com/qodo-ai/pr-agent)（原 CodiumAI PR-Agent）
- **GitHub Stars**: 18k+
- **定位**: 开源 AI 驱动的 PR 审查 Agent
- **平台**: GitHub / GitLab / Bitbucket / Azure DevOps / Gitea
- **部署**: CLI / GitHub Actions / Docker / Webhook / 自托管
- **模型**: OpenAI GPT / Claude / DeepSeek 等多模型支持

### 10.2 架构设计：多工具分离

PR-Agent 的核心设计理念是**工具分离**——不是一个巨大的 prompt 做所有事，而是拆成独立工具，每个工具负责一个明确职责：

| 工具 | 职责 | 对标我们的角色 |
|------|------|----------------|
| `/review` | 扫描 PR，生成反馈（安全、性能、测试、工作量评估等） | **QA Agent 审查报告** |
| `/improve` | 生成可执行的代码改进建议（带 diff） | **QA Agent 修复建议** |
| `/describe` | 自动生成 PR 描述（标题+摘要+标签） | — |
| `/ask` | 针对代码提问 | SA/PM 交互 |
| `/help_docs` | 自动关联文档变更 | 需求追溯 |

**关键洞察**：`/review` 和 `/improve` 的分离正好对应了我们的设计——QA 报告（发现问题）和修复建议（解决问题）是两个独立输出。PR-Agent 用**两个独立的 LLM 调用**实现，而非塞进同一个 prompt。

### 10.3 `/review` 工具的审查维度（核心）

PR-Agent 的审查维度以**可配置的子模块**形式实现，每个维度独立开关：

| 维度 | 配置项 | 默认 | 说明 |
|------|--------|------|------|
| **安全审查** | `require_security_review` | ✅ ON | 检测安全漏洞和脆弱性 |
| **测试检查** | `require_tests_review` | ✅ ON | 检查 PR 是否包含测试 |
| **审查工作量** | `require_estimate_effort_to_review` | ✅ ON | 评估审查此 PR 需要的工作量（1-5 分） |
| **开发时间估算** | `require_estimate_contribution_time_cost` | ❌ OFF | 估算高级开发者完成此改动的时间 |
| **PR 拆分建议** | `require_can_be_split_review` | ❌ OFF | 检查 PR 是否包含多个主题，建议拆分 |
| **TODO 扫描** | `require_todo_scan` | ❌ OFF | 列出代码中的 TODO 注释 |
| **Ticket 合规** | `require_ticket_analysis_review` | ✅ ON | 检查 PR 是否满足关联的 GitHub/Jira Ticket 要求 |
| **评分** | `require_score_review` | ❌ OFF | 对 PR 整体打分 |
| **最大发现数** | `num_max_findings` | 3 | 控制输出量 |

**每个发现项还自动打标签**：
- `possible security issue` — 安全问题自动打标签
- `review effort [x/5]` — 审查工作量自动打标签
- `ticket compliance` — Ticket 合规程度（Fully/Partially/Not compliant）

**可借鉴点**：
1. **维度开关设计**：每个审查维度都是独立可配置的，不搞一刀切。这比我们设计的"全部维度必填"更灵活，但可以通过 `MUST`/`SHOULD` 权重来平衡
2. **Ticket 合规维度**：PR-Agent 会自动抓取关联的 Ticket 描述，对比 PR 代码是否满足需求。这直接对标我们的**需求追溯**维度，而且 PR-Agent 已有生产级实现
3. **工作量评估**：`effort to review [1-5]` 是一个巧妙的信号——告诉 PM 这个 PR 的审查复杂度，帮助 PM 决定是否需要更深入的审查

### 10.4 `/improve` 工具：可执行的修复建议

`/improve` 不是生成一段文字反馈，而是生成**可直接 commit 的代码建议**（git commit suggestion）：

**两种呈现模式**：
1. **Table 模式（推荐）**：表格形式，一行一建议（摘要 + 影响级别），用户点开看详细 diff
2. **Inline Comment 模式**：直接在代码行上标注建议，类似 GitHub inline review

**Best Practices 集成**：
- 支持 `best_practices.md` 文件——项目级的编码规范，Agent 据此生成针对性建议
- 支持**层级式** best practices（项目级 + 目录级），优先级高于通用规则
- 每个文件建议 <800 行，累计 <2000 行（防止上下文污染）

**可借鉴点**：
1. 修复建议必须是**可执行的**（带 diff），不是"建议你检查一下"这种模糊建议。这直接对标 ck 提出的"验证报告带修复建议"要求
2. `best_practices.md` 的思路可以泛化为我们的**项目级审查规则文件**：SA 不仅是生成 checklist，还可以输出一个 `review_rules.md`，包含项目特定的审查关注点

### 10.5 PR Compression Strategy（大改动处理）

这是 PR-Agent 最值得深入分析的工程创新——**如何在不丢失审查质量的前提下，处理任意大小的 PR**。

#### 策略 1：语言优先级排序

```
1. 排除二进制文件和非代码文件（图片、PDF 等）
2. 按仓库主要语言的使用频率排序文件
3. Python 文件优先于 JS 文件优先于 Markdown
   [[file.py, file2.py], [file3.js, file4.jsx], [readme.md]]
```

#### 策略 2：优先新增，压缩删除

```
1. 所有被删除的文件 → 合并为一个列表（deleted_files: [a.py, b.js]）
2. 文件 patch 中，纯删除的 hunk 全部移除
3. 只保留包含新增代码的 hunk
```

**理由**：审查重点是"新增了什么"，而非"删除了什么"。删除通常是低风险的。

#### 策略 3：自适应 Token 感知的文件裁剪

```
1. 用 tiktoken 计算 token 数
2. 在每种语言内，按 token 数降序排列文件
3. 依次将文件 patch 塞入 prompt，直到接近 token 上限
4. 剩余文件 → 缩略为「other modified files」列表
5. 如果还有空间 → 补充删除文件列表
6. 硬上限 → 直接截断，跳过剩余文件
```

#### 策略 4：非对称动态上下文

传统 diff 只展示 ±3 行上下文，PR-Agent 改为：

- **非对称**：改动之前的上下文比之后的更重要（理解"为什么改"比"改完后周围是什么"更重要）
- **动态**：上下文窗口自动扩展到 enclosing component（函数/类边界），而非固定行数
- **有上限**：防止一个巨大函数吃掉所有 context budget

**可借鉴点**：
1. 这套策略**直接解决我们的 Token 成本问题**（空白点 3）。我们不需要从零设计分级策略，可以借鉴 PR-Agent 的思路：
   - 小改动 → 全量审查（类似 Small PR）
   - 大改动 → 压缩策略 + 按语言优先级（类似 Large PR）
   - 超大改动 → 分块审查，每块独立输出，最终合并
2. "优先新增、压缩删除"的思路可以用于我们的 `.staging/` 审查：QA 优先审查新增文件和新增代码，跳过纯删除
3. 非对称动态上下文可以直接用于我们的代码读取策略

### 10.6 Self-Reflection 机制（自我纠错）

PR-Agent 在 `/improve` 工具中实现了**自我反思**流程：

```
Step 1: AI 生成 N 个建议（初始排序）
Step 2: 将所有建议一次性提交给 AI 做二次评估
Step 3: AI 对每个建议打分（0-10）+ 给出理由
Step 4: 按分数重新排序，剔除 0 分建议
Step 5: 可选：过滤低于用户阈值（如 <4 分）的建议
```

**关键设计决策**：
- **批量评估优于逐个评估**：一次性展示所有建议让 AI 评估，比逐个评估能做出更合理的判断（因为有了全局比较的上下文）
- **0 分 = 错误建议**：直接剔除，不展示给用户
- **用户可设阈值**：`suggestions_score_threshold = 4` 只展示 4 分以上建议

**可借鉴点**：
1. 这直接对应我们的 **Meta-QA** 需求（空白点 1）。PR-Agent 用一个简单的 self-reflection 机制就显著提升了建议质量，不需要引入额外的 Agent 角色
2. **批量评估**的思路可以用于我们的 QA 报告：QA 完成所有维度审查后，做一轮 self-reflection，重新评估每个发现的优先级和置信度
3. 0 分剔除机制可以帮 QA Agent **自动过滤误报**——这在红蓝对抗模式下尤其重要（QA 可能过于激进地报假 bug）

### 10.7 PR-Agent 的局限

| 局限 | 说明 |
|------|------|
| **单 Agent 审查** | 不像 Compound Engineering 有 15 个专项 reviewer，PR-Agent 本质上是一个 Agent 按维度串行审查 |
| **无知识沉淀** | 每次 PR 审查是独立的，不积累历史经验 |
| **无 TDD 强制** | 只是审查已提交的代码，不约束编码过程 |
| **无对抗性设计** | 审查者是"助手"而非"挑刺者"，反馈风格偏向建设性而非对抗性 |
| **无沙箱验证** | 不运行代码，只做静态分析 |
| **审查深度有限** | `num_max_findings = 3` 意味着默认只报告 3 个发现，可能遗漏 |
| **依赖 Git 平台** | 与 PR 流程强绑定，不适用于我们的 `.staging/` 审查场景 |

### 10.8 对 virtual-rnd-team QA 的可借鉴点总结

| 编号 | 借鉴点 | 来源 | 对标我们的设计 |
|------|--------|------|----------------|
| B1 | **审查维度可配置开关** | /review 配置项 | 维度清单标准化（§7.2） |
| B2 | **Ticket 合规自动检查** | require_ticket_analysis_review | 需求追溯维度 |
| B3 | **工作量评估信号** | effort to review [1-5] | 帮助 PM 决定审查深度 |
| B4 | **修复建议必须可执行（带 diff）** | /improve 工具 | 验证报告带修复建议 |
| B5 | **项目级审查规则文件** | best_practices.md | SA 输出 review_rules.md |
| B6 | **PR Compression（Token 成本控制）** | 压缩策略 4 步 | 解决空白点 3（Token 分级） |
| B7 | **非对称动态上下文** | Dynamic Context | 代码读取优化 |
| B8 | **Self-Reflection 自我纠错** | /improve self-reflection | 解决空白点 1（Meta-QA） |
| B9 | **批量评估优于逐个评估** | self-reflection 设计 | QA 报告二次校验 |
| B10 | **0 分剔除误报机制** | score = 0 剔除 | 红蓝对抗模式下的假 bug 过滤 |

### 10.9 未被 PR-Agent 覆盖的能力（需自行设计）

以下能力 PR-Agent 不提供，但我们的方案 D 需要：

- ❌ 红蓝对抗（Code Agent vs QA Agent 的对立角色）
- ❌ TDD 强制与监督
- ❌ 知识沉淀（Compound 步骤）
- ❌ 沙箱环境验证（运行时测试）
- ❌ 多 Agent 并行审查
- ❌ 增量回归测试
- ❌ 测试质量验证（变异测试）

---

## 11. 调研：CodeMender — AI 安全漏洞自动修复（2026-04-11）

### 11.1 来源

- **项目**: Google DeepMind CodeMender
- **发布时间**: 2025-10
- **定位**: AI 驱动的代码安全漏洞自动发现与修复 Agent
- **底层模型**: Gemini Deep Think
- **运营数据**: 6 个月内已向开源项目提交 **72 个安全补丁**，包括 450 万行代码级别的修复
- **审核方式**: 所有补丁在提交 upstream 前均由人类研究员审核
- **开源状态**: 非开源（研究项目），但技术思路公开

### 11.2 核心架构：多 Agent + 多工具验证

CodeMender 的架构可以概括为：**一个修复 Agent + 多个验证工具 + 一个 Critique Agent**

```
CodeMender Agent
    │
    ├── 工具层（推理 + 定位根因）
    │   ├── Debugger（调试器）
    │   ├── Source Code Browser（源码浏览器）
    │   ├── Code Search Tool（代码搜索）
    │   └── LLM Judge Tool（功能等价性验证）
    │
    ├── 验证层（多维度自动验证）
    │   ├── 静态分析（Static Analysis）
    │   ├── 动态分析（Dynamic Analysis）
    │   ├── 差分测试（Differential Testing）
    │   ├── 模糊测试（Fuzzing）
    │   └── SMT 求解器（SMT Solver）
    │
    └── Critique Agent（回归验证）
        ├── 对比原始代码 vs 修改后代码的差异
        ├── 验证修改是否引入回归
        └── 检测到回归 → 触发自修复循环
```

### 11.3 双模式：响应式修复 + 主动式加固

#### 模式 1：响应式（Reactive）— 修复已知漏洞

当漏洞被发现后（如通过 fuzzing 发现的 crash）：
1. Agent 用 Debugger + Source Code Browser + Code Search 定位**根因**
2. 注意：根因往往不在 crash 点。例如一个 heap buffer overflow 的 crash，实际根因可能是 XML 解析时的栈管理错误
3. Agent 设计补丁，只修改必要的代码（最小改动原则）
4. 进入自动验证流程

#### 模式 2：主动式（Proactive）— 消除整类漏洞

不等待漏洞被发现，而是主动改写代码使其更安全：
- **实际案例**: 对 libwebp（广泛使用的图片压缩库）应用 `-fbounds-safety` 注解
  - 注解后，编译器自动添加边界检查
  - 直接消除了**整类** buffer overflow/underflow 漏洞
  - 该库之前的 CVE-2023-4863（被用于零点击 iOS 漏洞利用）在这种注解下不可能发生
- **关键能力**: Agent 能处理自身修改引入的编译错误和测试失败，自动修正

### 11.4 自动验证流程（核心亮点）

CodeMender 不会把未经验证的补丁展示给人类。验证是多维度的：

| 验证维度 | 工具 | 验证内容 |
|----------|------|----------|
| **根因正确性** | Debugger + Code Search | 补丁修复的是否是真正的根因（而非表面症状） |
| **功能等价性** | LLM Judge Tool | 修改后功能是否与原始行为一致 |
| **无回归** | Critique Agent + Differential Testing | 修改是否引入新 bug |
| **静态安全** | Static Analysis | 是否引入新的静态分析警告 |
| **动态安全** | Fuzzing | 是否能被模糊测试发现新问题 |
| **形式化安全** | SMT Solver | 是否满足安全不变量 |
| **风格合规** | 代码审查 | 是否符合项目编码规范 |

**验证失败时的自修复循环**：
```
Agent 生成补丁 → 验证 → 发现编译错误/测试失败
    → Agent 分析失败原因 → 修正补丁 → 重新验证 → 循环
```

**实际案例**：Agent 在为 libwebp 添加注解时遇到编译错误，自动分析错误并修正，然后继续；用 LLM Judge 验证功能等价性时检测到行为变化，自动回滚并重新设计方案。

### 11.5 Critique Agent（与 PR-Agent Self-Reflection 的对比）

| 维度 | PR-Agent Self-Reflection | CodeMender Critique Agent |
|------|-------------------------|------------------------|
| **触发时机** | `/improve` 生成建议后 | 补丁生成后、提交给人类前 |
| **评估对象** | 文本建议（代码片段） | 实际代码 diff |
| **评估方式** | LLM 打分（0-10） | 对比原始代码 vs 修改代码的差异 |
| **自修复能力** | ❌ 仅过滤低分建议 | ✅ 检测到回归后触发 Agent 重新修改 |
| **验证深度** | 浅层（纯文本分析） | 深层（静态/动态/fuzzing/SMT） |
| **成本** | 低（一次额外 LLM 调用） | 高（多工具链 + 可能多次循环） |

**关键差异**：PR-Agent 的 self-reflection 是"过滤"，CodeMender 的 critique 是"验证 + 自修复"。我们的 QA 方案需要两者的结合——用 self-reflection 做初步过滤，用验证工具链做深度确认。

### 11.6 对 virtual-rnd-team QA 的可借鉴点总结

| 编号 | 借鉴点 | 来源 | 对标我们的设计 |
|------|--------|------|----------------|
| C1 | **多工具验证链** | 验证层 6 种工具 | QA 安全维度不应只做静态扫描，应集成多工具 |
| C2 | **根因分析优先于表面修复** | Debugger + Code Search | QA 报告的修复建议应指向根因，而非只描述表面现象 |
| C3 | **Critique Agent 自修复循环** | Critique Agent | 修复→复检循环的具体实现参考 |
| C4 | **验证失败不展示给人类** | 只展示高质量补丁 | QA 的 2 轮修复上限可以参考：前 2 轮内部消化，第 3 轮才上报 PM |
| C5 | **LLM Judge 做功能等价性验证** | LLM Judge Tool | 回归测试的一种低成本实现 |
| C6 | **主动式加固思维** | Proactive Mode | QA 不只找 bug，还应检查代码是否使用了不安全的数据结构/API |
| C7 | **Agent 能处理自身修改的副作用** | 自修复循环 | Code Agent 修复后也应验证没有引入新问题 |

### 11.7 CodeMender 的局限

| 局限 | 说明 |
|------|------|
| **非开源** | 无法直接复用代码，只能借鉴架构思路 |
| **仅聚焦安全** | 不覆盖性能、架构、功能正确性等其他维度 |
| **依赖 Gemini Deep Think** | 对模型能力要求高（深度推理），通用模型可能达不到同等效果 |
| **Token 消耗极高** | 多工具验证 + 自修复循环，单次修复成本远高于简单代码审查 |
| **不适用于日常开发审查** | 更像是"安全专家"而非"代码审查员" |

### 11.8 与 PR-Agent 的互补关系

| 维度 | PR-Agent | CodeMender |
|------|----------|------------|
| **定位** | 通用代码审查 | 安全漏洞修复 |
| **审查广度** | 宽（安全+性能+测试+Ticket 合规） | 深（仅安全，但极深） |
| **验证方式** | 静态文本分析 | 静态+动态+fuzzing+SMT |
| **自修复** | ❌ | ✅ |
| **成本** | 低（~30s，单次 LLM 调用） | 高（多工具+多轮循环） |
| **适用场景** | 每次 PR | 发现安全漏洞后 |

**融合建议**：PR-Agent 的广度 + CodeMender 的深度 = 理想的安全审查维度。日常审查用 PR-Agent 级别的检查，发现可疑安全问题时升级到 CodeMender 级别的深度验证。

---

## 12. 研讨 #8：QA 独立化 + 核心维度 Checklist（2026-04-11）

### 12.1 设计原则调整

ck 明确当前阶段核心目标：**把 QA 从 devops-agent 的模式变成独立 Agent，让它真能干活**。

- Meta-QA、SWE-EVO 评估等话题**降级为 P3**，等 QA 跑过真实项目有数据后再讨论
- 当前聚焦：独立化 + 多维度审查 + 红蓝对抗 + checklist 穷举

### 12.2 QA Agent 独立化方案

| 维度 | 现状（devops-agent 模式） | 目标（独立 QA Agent） |
|------|--------------------------|---------------------|
| **触发** | 作为 devops-agent 的一种模式调用 | PM 通过 `sessions_spawn` 独立派发 |
| **输入** | PM 传入参数 | PM 传入：`.staging/` 路径 + PRD + checklist |
| **输出** | qa_report.md | qa_report.md（含 checklist 结论 + 修复建议） |
| **能力** | 单维度功能验证 | 4 核心维度审查 + 红蓝对抗 |
| **交互** | 无独立生命周期 | 独立 session，可多轮修复→复检循环 |

**核心变更**：
1. **角色定义**：从 devops-agent 的子模式 → 独立 Agent
2. **输入协议**：PM 传入的上下文（PRD 摘要 + checklist + staging 路径）
3. **审查流程**：黑盒扫 → 白盒审查 → 逐维度填 checklist → 输出报告
4. **修复循环**：最多 2 轮 Code Agent 修复 → QA 复检
5. **报告格式**：标准化 checklist + 修复建议（带文件/行号/diff）

### 12.3 4 个核心维度 Checklist 模板

> SA 在 baseline 阶段根据项目特点从模板中选择适用的检查项，可增减。

#### 维度 1：功能正确性（Functional Correctness）

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| F1 | 每个 User Story 至少有 1 个正向测试用例通过 | PRD User Story 数 = 通过的测试数 | test_plan.md + 测试输出 |
| F2 | 每个 User Story 至少有 1 个反向测试用例通过 | 边界用例覆盖 | test_plan.md + 测试输出 |
| F3 | API 接口与 architecture.md 中的 spec 一致 | 请求/响应格式匹配 | architecture.md + 代码 diff |
| F4 | 数据模型与 DB schema/migration 一致 | 字段类型、约束匹配 | migration 文件 + 代码 |
| F5 | 状态转换逻辑正确（如有状态机） | 状态图与实现匹配 | architecture.md + 代码逻辑 |
| F6 | 默认值、初始化、空值处理符合 PRD 要求 | 无未初始化访问 | 代码扫描 |

#### 维度 2：代码质量（Code Quality）

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| Q1 | 单函数不超过 50 行（如有异议可调整） | 行数统计 | 代码扫描 |
| Q2 | 无重复代码（DRY），相似逻辑已抽象 | 无 >10 行的重复片段 | 代码扫描 |
| Q3 | 命名规范：变量/函数/类名有意义且一致 | 无 `tmp1`、`data2` 等 | 代码审查 |
| Q4 | 错误处理：外部调用有 try-catch/Result 类型 | 无裸 panic/unwrap | 代码扫描 |
| Q5 | 日志规范：关键路径有日志，无 DEBUG 级别泄漏 | 日志级别合理 | 代码扫描 |
| Q6 | 无硬编码的敏感信息（密码、密钥、URL） | grep 敏感模式 | 代码扫描 |
| Q7 | 导入管理：无未使用的 import | lint 通过 | lint 输出 |

#### 维度 3：安全性（Security）

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| S1 | 无 SQL 注入风险（使用参数化查询） | 无字符串拼接 SQL | 代码扫描 |
| S2 | 无 XSS 风险（输入转义/消毒） | 用户输入有处理 | 代码扫描 |
| S3 | 无路径遍历风险（路径拼接有校验） | 文件操作路径有 sanitize | 代码扫描 |
| S4 | 认证/授权检查在 API 层而非仅前端 | 后端有 auth middleware | 代码审查 |
| S5 | 敏感数据不记录到日志 | 无密码/token 明文日志 | 代码扫描 |
| S6 | 依赖无已知高危 CVE | 依赖审计通过 | `npm audit` / `cargo audit` |
| S7 | 环境变量用于配置，无硬编码凭证 | `.env` 引用 | 代码扫描 |

#### 维度 4：架构合规（Architecture Compliance）

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| A1 | 目录结构与 architecture.md 定义的模块划分一致 | 文件位置匹配 | 目录树 vs 架构图 |
| A2 | 模块间依赖方向正确（无循环依赖） | 依赖图无环 | import 分析 |
| A3 | 新增的 API endpoint 在 architecture.md 中有定义 | 无未规划的 API | diff vs spec |
| A4 | 数据流向与架构设计一致 | 调用链匹配 | 代码跟踪 |
| A5 | 配置管理方式与架构设计一致 | 配置文件格式/位置 | 代码扫描 |
| A6 | 技术选型未超出 architecture.md 规定的范围 | 无引入新框架/库 | 依赖 diff |

### 12.4 Checklist 使用规则

1. **SA 在 baseline 阶段生成项目级 checklist**，从上述模板中选择适用的检查项，可增减
2. **每个检查项必须有独立结论**：`PASS` / `FAIL` / `WARN` + 说明
3. **结论必须附带证据**：引用具体文件/行号/测试用例/工具输出
4. **缺项 = 报告不完整**，PM 不得放行
5. **MUST 项 FAIL = 阻断**，SHOULD 项 FAIL = PM 裁定

---

## 13. 研讨 #9：Token 分级策略（2026-04-11）

### 13.1 改动规模分级

| 级别 | 触发条件 | 审查范围 | 预期 Token 消耗 |
|------|---------|---------|----------------|
| **L（轻量）** | 改动 ≤ 3 文件 且 ≤ 200 行新增 | 4 维度全量审查 | ~15-20k tokens |
| **M（标准）** | 改动 ≤ 10 文件 或 ≤ 500 行新增 | 4 维度全量审查，大文件用非对称上下文 | ~30-50k tokens |
| **S（深度）** | 改动 > 10 文件 或 > 500 行新增 | 全量 + SA 抽查 + 分块审查 | ~60-100k tokens |

### 13.2 核心规则

1. **PM 在派发 QA 时自动判断级别**（基于 `.staging/` 的文件数和行数统计）
2. **L/M/S 决定审查深度，但 checklist 项数不变**——无论哪个级别，所有检查项都必须填写
3. **S 级触发额外措施**：
   - 分块审查（按模块/目录拆分，每块独立填 checklist）
   - 每块的 checklist 之间交叉检查是否有遗漏的模块间影响
   - SA 抽查（如果有 SA 资源的话）

### 13.3 代码读取策略（借鉴 PR-Agent）

1. **优先新增代码**：`git diff --stat` 找出新增文件和新增行，优先审查
2. **语言优先级**：按仓库主要语言排序（主语言文件优先审查）
3. **非对称上下文**：每个改动点向上扩展到 enclosing function/class，向下只取 3 行
4. **大文件裁剪**：单文件超过 500 行时，只读取包含改动的函数/类 + 上下文

### 13.4 与现有流程的集成

```
PM 分析 .staging/ → 判断级别 (L/M/S)
    → 派发 QA Agent（附带级别信息）
        → QA 按级别选择读取策略
        → QA 填写 checklist（全部维度，不因级别跳过）
        → QA 输出报告 + 级别声明
    → PM 根据报告 + 级别决定是否需要额外措施
```

### 13.5 待确认（已通过）
- L/M/S 阈值（3 文件/200 行、10 文件/500 行）✅
- S 级暂用单 Agent 分块串行，不拆多 sub-agent ✅

---

## 14. 研讨 #10：回归测试自动化（2026-04-11）

### 14.1 方案：回归套件 + 影响范围推断

```
                    ┌──────────────────────┐
                    │  regression_suite.json │
                    │  (持续累积的回归用例)   │
                    └──────────┬───────────┘
                               │
                    ┌──────────▼───────────┐
                    │  影响范围推断          │
                    │  (git diff + import    │
                    │   分析 → 受影响的模块)  │
                    └──────────┬───────────┘
                               │
              ┌────────────────┼────────────────┐
              │                │                │
         全量回归         选择性回归          无需回归
      (S级改动)          (M级改动)          (L级纯新增)
```

### 14.2 回归套件维护（`regression_suite.json`）

```json
{
  "version": "1.0",
  "project": "smart-todo",
  "last_updated": "2026-04-11",
  "test_cases": [
    {
      "id": "R001",
      "name": "创建 Todo 后 Inbox 视图显示",
      "module": "todo-crud",
      "command": "npm test -- --grep \"should appear in inbox\"",
      "type": "automated"
    }
  ]
}
```

**维护规则**：
- 每次 QA 审查通过后，将本次新增的关键测试用例追加到套件
- SA 在 baseline 阶段生成初始回归套件（基于已有测试）
- 随迭代持续增长，不删除旧用例

### 14.3 影响范围推断

1. `git diff` 当前迭代改动的文件
2. 分析改动文件的 import 依赖（被哪些模块引用）
3. 映射到 `regression_suite.json` 中的 module 字段
4. 筛选出受影响的测试用例

### 14.4 回归策略与分级绑定

| 级别 | 回归策略 | 理由 |
|------|---------|------|
| **L** | 跑新增测试 + 受影响模块的回归用例 | 小改动影响面小 |
| **M** | 跑新增测试 + 受影响模块 + 核心路径回归 | 中等改动需更大覆盖 |
| **S** | 全量回归 | 大改动可能影响任何模块 |

核心路径回归：从套件中标记 `critical: true` 的用例，无论是否受影响都跑。

### 14.5 回归结果纳入 QA 报告

```markdown
## 回归测试

| 项目 | 内容 |
|------|------|
| 级别 | L（轻量） |
| 改动文件 | 2 个 |
| 受影响模块 | todo-crud |
| 跑的用例 | R001, R002, R003（3/12） |
| 结果 | 3 PASS, 0 FAIL |
| 跳过的用例 | R004-R012（不受影响） |
| 结论 | PASS |
```

### 14.6 分阶段落地

**Phase 1（当前）**：QA 只跑当前迭代的测试用例 + 手动标记核心路径测试（SA 在 baseline 时指定）
**Phase 2（后续）**：引入 `regression_suite.json` + 自动影响范围推断

### 14.7 待确认（已通过）
- Phase 1 先简化落地 ✅
- Phase 2 待 QA 跑过真实项目后再推进 ✅

---

## 15. 研讨 #11：知识沉淀机制（2026-04-11）

### 15.1 决策：A+B 混合方案

**Phase 1**：
1. `docs/solutions/` 目录存储详细方案（Markdown，含上下文、根因、解决方案、适用场景）
2. QA 在每次审查完成后，如果发现了有复用价值的模式，自动写入一条
3. 项目根目录维护一份**精简摘要**（`CLAUDE.md` 或等效配置），只记最关键的规则

**Phase 2**（QA 跑通后）：
- 引入结构化索引，支持语义检索
- SA 在 baseline 阶段自动检索相关 learnings 注入到 checklist 中

### 15.2 沉淀标准

| 值得沉淀 | 不值得沉淀 |
|---------|----------|
| 一类 bug 的通用修复模式 | 一次性拼写错误 |
| 架构决策及其原因 | 临时性的调试方案 |
| 安全漏洞的根因分析 | 显而易见的 lint 警告 |
| 性能优化的有效手段 | 随项目而异的业务逻辑 |
| 测试中发现的隐蔽边界条件 | 正常路径的测试失败 |

### 15.3 存储格式

```markdown
# S001: SQL 注入防护模式

- **发现时间**: 2026-04-11
- **项目**: smart-todo
- **维度**: 安全（S1）
- **问题**: Code Agent 使用字符串拼接构建 SQL
- **根因**: ORM 默认查询方法不支持复杂条件时，开发者倾向手动拼接
- **解决方案**: 使用参数化查询占位符
- **通用性**: 高（适用于所有使用数据库的项目）
- **标签**: [security, sql-injection, parameterized-query]
```

---

## 16. 研讨 #12：QA 验证维度 — 运行时验证（2026-04-11）

### 16.1 决策：4 静态维度锁定 + 运行时维度按语言分阶段引入

**Phase 1 核心维度（4 个静态）**：功能正确性、代码质量、安全性、架构合规

**Phase 1 运行时维度（新增，仅 Python B/S 架构）**：
- R1: 运行时验证（服务启动 + API 响应 + 浏览器截图）
- R2: 日志/指标验证（启动后无 ERROR 日志）

**Phase 2 扩展**：Rust/Tauri、Node.js/React、Go 等其他架构的运行时验证

### 16.2 Python B/S 架构运行时验证设计

适用框架：Flask / Django / FastAPI

#### R1: 运行时验证 Checklist

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| R1.1 | 服务能正常启动，无启动报错 | 进程存活 + 端口监听 | `exec` 启动 + 端口检查 |
| R1.2 | 核心 API 端点返回预期状态码 | 200/201 for 正常请求 | HTTP 请求 + 响应码 |
| R1.3 | 核心 API 端点返回正确数据格式 | JSON schema 匹配 | 响应体校验 |
| R1.4 | 前端页面可访问且渲染正常 | 页面加载无白屏 | browser 工具截图 |
| R1.5 | 前端核心交互路径可用（按钮点击、表单提交等） | 操作后状态变化正确 | browser 工具交互 + 截图对比 |
| R1.6 | 错误页面正常展示（404、500 等） | 非白屏，有错误提示 | 请求不存在的路由 |
| R1.7 | 数据库连接正常，CRUD 操作完整 | 增删改查均通过 | API 请求序列 |

#### R2: 日志/指标验证 Checklist

| # | 检查项 | 判定依据 | 证据来源 |
|---|--------|---------|--------|
| R2.1 | 启动后 30 秒内无 ERROR 级别日志 | 日志过滤 ERROR=0 | `exec` 读日志 |
| R2.2 | 无未处理的异常堆栈 | 无 traceback 输出 | 日志扫描 |
| R2.3 | 核心请求的响应延迟 < PRD 阈值（如有） | P99 < 阈值 | HTTP 计时 |
| R2.4 | 无内存泄漏信号（如连续请求后内存持续增长） | 内存曲线平稳 | 监控工具（可选） |

### 16.3 运行时验证的执行流程

```
QA 接收任务（staging 路径 + PRD + checklist）
    │
    ├── Phase A: 静态审查（4 核心维度）
    │   └── 读代码 + 跑测试 → 填写 F/Q/S/A checklist
    │
    ├── Phase B: 运行时验证（仅 Python B/S 项目）
    │   ├── 1. 启动服务（Flask/Django/FastAPI）
    │   ├── 2. 检查启动日志（R2.1, R2.2）
    │   ├── 3. API 端点验证（R1.2, R1.3, R1.7）
    │   ├── 4. 前端验证（R1.4, R1.5, R1.6）
    │   └── 5. 性能检查（R2.3, R2.4，可选）
    │
    └── 合并报告 → 输出 qa_report.md
```

### 16.4 运行时验证失败时的处理

- R1.1（服务启动失败）→ **阻断**，Code Agent 必须修复后才能继续后续验证
- R1.2-R1.7 部分失败 → 标记 FAIL，进入修复→复检循环
- R2 维度 FAIL → 根据 SHOULD/MUST 权重决定（日志 ERROR 通常 MUST 阻断）

### 16.5 SA baseline 阶段的适配

SA 在 baseline 时判断项目技术栈：
- **Python B/S** → checklist 中包含 R1 + R2 维度
- **其他架构** → checklist 中不含运行时维度（Phase 1）
- SA 同时标记项目的启动方式（`python manage.py runserver` / `uvicorn main:app` 等），供 QA 使用

---

## 17. 研讨 #13：沙箱方案（2026-04-11）

### 17.1 决策：按场景组合使用

| 验证阶段 | 使用的沙箱方案 | 理由 |
|---------|--------------|------|
| 静态审查（代码扫描、lint、测试） | **A: OpenClaw sandbox**（默认） | sub-agent 本身就在 sandbox 中，零额外配置 |
| Python B/S 运行时验证 | **E: uv 虚拟环境**（优先）/ **C: Docker 容器**（备选） | uv 更轻量快速，Docker 用于需要完整隔离的场景 |
| 多服务联调（前端 + 后端 + DB） | **D: Docker Compose** | Phase 2，当前不需要 |
| 代码对比/多版本审查 | **B: Git Worktree** | 并行查看不同版本的代码 |

### 17.2 Python B/S 运行时验证：uv 优先策略

**uv 优先，Docker 备选**：

| 条件 | 方案 | 理由 |
|------|------|------|
| 项目有 `pyproject.toml` / `uv.lock` | **uv venv + uv pip install** | 最快，秒级启动 |
| 项目有 `requirements.txt` | **uv venv + pip install -r** | 兼容旧项目 |
| 项目有 Dockerfile | **Docker 容器**（可选，当需要完整隔离时） | 隔离更强但启动更慢 |
| 无上述文件 | **uv venv + 手动安装** | QA 根据 import 推断依赖 |

#### uv 验证流程

```
QA 进入运行时验证阶段（Phase B）
    │
    ├── 1. 检测项目环境配置
    │   ├── pyproject.toml / uv.lock → uv sync
    │   ├── requirements.txt → uv venv + pip install
    │   └── 无配置 → uv venv + 推断依赖安装
    │
    ├── 2. 启动服务（后台进程）
    │
    ├── 3. 等待服务就绪（端口探测 / 健康检查）
    │
    ├── 4. 执行 R1 + R2 维度验证
    │
    ├── 5. 停止服务进程
    │
    └── 6. 清理虚拟环境
```

### 17.3 通用方案能力对比

| 方案 | 隔离级别 | 启动速度 | 依赖 | 适用场景 |
|------|---------|---------|------|---------|
| **A: OpenClaw sandbox** | 进程级 | 秒级 | 无 | 静态审查、测试执行 |
| **B: Git Worktree** | 文件系统级 | 秒级 | git | 多版本代码对比 |
| **C: Docker 容器** | 完整隔离 | 秒-分钟 | Docker + 镜像 | 需要强隔离的运行时验证 |
| **D: Docker Compose** | 多服务隔离 | 分钟级 | Docker Compose | 前后端联调、数据库联调 |
| **E: uv 虚拟环境** | 进程+依赖级 | 秒级 | uv | Python 项目运行时验证（优先） |

### 17.4 SA baseline 阶段的适配

SA 在 baseline 时标记：
- 项目是否有 `pyproject.toml` / `uv.lock` / `requirements.txt`
- 项目的启动命令（`uvicorn main:app` / `python manage.py runserver` 等）
- 是否需要数据库（需要则考虑 Docker 或 SQLite）
- 是否需要 Docker（复杂依赖 / 需要强隔离时）

---

## 18. 文档自审报告（2026-04-11）

> 杰青对本文档进行系统性审查后的发现，供 ck 参考。

### 18.1 已有内容的优势

1. **调研深度够**：CE、Superpowers、Harness Engineering 三个项目都有完整的"原理→机制→局限→对比"链条，不是浮于表面
2. **决策链清晰**：7 次研讨记录形成完整决策链，从痛点→调研→方案→逐项决策→机制细化，逻辑连贯
3. **融合设计合理**：方案 D 把三者优势结合，不是简单堆叠而是真正互补

### 18.2 研讨内容中的不足与空白点

#### 空白 1：缺少「Agent 自身能力的质量评估」维度（Meta-QA）

整个文档讨论的都是"QA 审查 Code Agent 的产出"，但**没有人审查 QA Agent 自身的工作质量**。这是一个元问题：
- QA Agent 漏报了一个 bug，谁来检测这个漏报？
- QA Agent 的 checklist 填了全 PASS，但实际存在缺陷，怎么防？

**建议方向**：
- 引入 **Meta-QA / 审计角色**（可由 PM 兼任，或 SA 抽查）
- QA 报告应包含**置信度声明**（"我有多大把握这些检查是充分的"）
- 参考 SWE-Bench 的做法：定期用已知 bug 的代码库对 QA 做盲测

#### 空白 2：缺少「回归测试的自动化策略」

文档多次提到"回归测试"作为 QA 维度之一，但没有具体设计如何自动化：
- 增量开发时，怎么确保新代码没破坏旧功能？
- 是跑全部测试？还是智能选择？谁来决定？

**建议方向**：
- 借鉴 `git diff` + AST 分析做**影响范围推断**，只跑相关测试
- 每次迭代维护一个 `regression_suite.json`（关键路径测试清单）
- QA Agent 自动更新回归套件：新功能上线 → 补充回归测试用例

#### 空白 3：缺少「Token 成本控制与分级策略」

方案 D 的 Token 消耗标记为"高"，但没有具体分析成本模型和分级策略：
- 一个完整审查循环大概消耗多少 token？
- 有没有"经济模式"——针对小改动跳过部分维度？
- 什么情况下触发完整审查 vs 精简审查？

**建议方向**：
- 定义**审查分级**：S（完整全维度）、M（核心维度）、L（仅功能验证），根据改动规模自动选择
- 每个维度的 token 预算上限（防止某个维度无限展开）
- 总预算上限 + 超出时的降级策略

#### 空白 4：研讨 #4 和 #5 内容高度重叠

研讨 #4（逐项决策）和 #5（维度穷举原则）有大量重复内容（维度粒度、维度来源、红蓝对抗、证明责任）。建议合并为一次研讨记录，或用交叉引用避免冗余。

### 18.3 遗漏的开源项目/方向（建议补充调研）

#### (1) Qodo PR-Agent（原 CodiumAI PR-Agent）— AI 代码审查的生产级实现

| 属性 | 说明 |
|------|------|
| **项目** | [qodo-ai/pr-agent](https://github.com/qodo-ai/pr-agent) |
| **Stars** | 18k+ |
| **定位** | 开源 AI 驱动的 PR 审查 Agent，支持 GitHub/GitLab/Bitbucket/Azure DevOps |

**为什么值得看**：
- 采用了**多工具分离架构**：`/review`、`/describe`、`/improve`、`/ask` 各司其职
- 有成熟的 **PR Compression 策略**——处理大改动时如何分块审查而不丢失上下文
- **审查分类维度**直接对标我们设计的 checklist：安全、性能、代码质量、测试覆盖等

**可借鉴点**：
- 其 `configuration.toml` 允许按项目自定义审查类别，正是 §7.2 维度清单标准化的参考实现
- PR Compression 策略可以解决"大改动审查 token 爆炸"的问题
- 工具分离的架构设计（而非全部塞进一个 agent prompt）更可维护

#### (2) Google DeepMind CodeMender — AI 安全漏洞自动修复

| 属性 | 说明 |
|------|------|
| **项目** | Google DeepMind 内部项目 |
| **发布时间** | 2025-10 |
| **定位** | AI 驱动的代码安全漏洞自动发现与修复 |

**为什么值得看**：
- 已向开源项目提交 **72 个安全补丁**，包含 450 万行代码级别的修复
- 采用**多 Agent 架构**：一个修复 Agent + 一个 critique Agent（验证修复是否引入回归）
- critique Agent 的"差异对比验证"思路与我们的 CR 报告机制高度一致

**可借鉴点**：
- **自动验证工具链**：静态分析 + 动态分析 + 差分测试 + 模糊测试 + SMT 求解器，可作为安全审查维度的工具支持
- critique Agent 模式：修复后自动对比 diff 验证无回归，可泛化到所有维度
- **实际运营数据**（72 个补丁/6 个月）比任何理论分析都有说服力

#### (3) SWE-Bench / SWE-EVO — Agent 评估基准

| 属性 | 说明 |
|------|------|
| **项目** | [swebench.com](https://www.swebench.com/) + SWE-EVO (arXiv 2512.18470) |
| **定位** | AI 编码 Agent 的标准 benchmark |

**为什么值得看**：
- SWE-Bench Verified 是当前标准（500 题人类过滤子集）
- **SWE-EVO** 测试"长程软件演化"能力——多轮迭代后代码是否仍然正确
- 最佳模型 gpt-5 在 SWE-Bench Verified 达 65%，但 SWE-EVO 仅 **21%**

**可借鉴点**：
- SWE-EVO 暴露了"长程质量衰减"问题——这恰恰是我们的核心痛点
- 可以借鉴评估方法来**度量 QA Agent 的有效性**：给 QA 已知 bug 的代码，看它能找出多少
- SWE-EVO 的"多轮迭代后评估"模式可测试知识沉淀机制是否真的让后续迭代更简单

#### (4) Mutahunter — LLM 增强的变异测试

| 属性 | 说明 |
|------|------|
| **项目** | Code Integrity Engineering 团队开源 |
| **定位** | 用 LLM 生成语义层面的代码变异，验证测试套件鲁棒性 |

**为什么值得看**：
- 传统变异测试只做语法层面变异（改 `>` 为 `>=`），Mutahunter 用 LLM 理解代码语义后生成**语义层面的变异**

**可借鉴点**：
- 变异测试作为 QA 的一部分：不仅跑测试，还验证"测试是否真的能发现 bug"
- 解决 Superpowers TDD 的盲区：测试通过 ≠ 测试有效，变异测试可暴露"弱测试"
- 与 QA 的"红蓝对抗"完美配合：变异测试是对测试套件的对抗

#### (5) Strix — AI 渗透测试 Agent

| 属性 | 说明 |
|------|------|
| **项目** | 开源项目（freeCodeCamp 报道） |
| **定位** | 自主规划和执行渗透测试的 AI Agent |

**为什么值得看**：
- 不是静态扫描，而是**动态攻击模拟**——"规划→执行→学习"循环

**可借鉴点**：
- 安全审查维度不应只做静态代码扫描，还应包含动态安全测试
- Strix 的"规划→执行→学习"循环可作为安全审查子 Agent 的工作模式

### 18.4 建议优先级

| 优先级 | 动作 | 理由 |
|--------|------|------|
| **P0** | 补充 PR-Agent 深度调研 | 最成熟的生产级多维度审查实现，直接对标我们的设计 |
| **P0** | 补充 CodeMender 深度调研 | 多 Agent 验证架构 + 实际运营数据，填补安全维度空白 |
| **P1** | 增加"Meta-QA"讨论 | 解决 QA 自身质量盲区问题 |
| **P1** | 补充 SWE-EVO 评估方法 | 解决"如何度量 QA 有效性"的问题 |
| **P2** | 补充 Mutahunter 调研 | 丰富测试质量验证手段 |
| **P2** | 增加 Token 分级策略 | 解决方案 D 的成本控制问题 |
| **P3** | 合并研讨 #4/#5 重复内容 | 文档整洁性 |
