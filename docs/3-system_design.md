# 虚拟研发团队系统设计方案 (全量详细设计 v3.9.1 Smart-Core)

## 1. 整体架构方案

### 1.1 架构愿景
本方案构建了一个基于多智能体（Multi-Agent）协作的闭环研发环境。核心设计理念是**"路径即基准，解耦即效率，隔离即安全"**。通过物理路径硬化、原子化全量部署以及既有项目增量扫描机制，确保 AI 代理在端到端研发过程中产生的任何资产均可溯源、可校验、无损耗。

### 1.2 逻辑架构图 (Mermaid)
```mermaid
graph TD
    User[段博/人类专家] -->|指令/决策| PM[项目经理老K]

    subgraph "管理层 Command & Control"
        PM -->|派生任务 + 人设注入| BA[分析师代理 BA]
        PM -->|派生任务 + 人设注入| SA[架构师代理 SA]
        PM -->|派生任务 + 人设注入| Dev[开发工程师代理 Coder]
        PM -->|派生任务 + 人设注入| QA[测试工程师代理 QA]
    end

    subgraph "核心质量协议 Core Protocols"
        BA --> Anchoring[引证式需求追溯协议]
        SA --> DesignPatch[防幻觉交叉审查锁]
        Dev --> CodeCitation[解耦式追踪索引单 Manifest]
        PM --> CommProtocol[沟通与反馈协议]
        PM --> AuditEngine[ID 完整性扫描引擎]
        PM --> ReviewEngine[ReviewEngine 自动审核]
        PM --> RetryDispatcher[失败分类与重试调度]
        PM --> SessionMonitor[子代理会话追踪与卡死检测]
    end

    subgraph "CLI 门禁层"
        PM --> CLI["openclaw pm CLI"]
        CLI --> InitCmd[init 初始化]
        CLI --> ApproveCmd[approve 专家审批]
        CLI --> CheckCmd[check 验锁]
        CLI --> PromoteCmd[promote 原子晋升]
        CLI --> AuditCmd[audit ID扫描]
        CLI --> SessionCmds[session-* 会话管理]
        CLI --> RetryCmds[retry-* 失败重试]
    end

    subgraph "项目工作区 Absolute Project Root"
        Direction[docs/design]
        Specs[docs/specs]
        Reviews[docs/reviews]
        Src[src]
        Tests[tests]
        Staging[.staging]
    end

    BA -->|输出锚点化 PRD| Staging
    SA -->|输出引证式方案 & 防幻觉签章| Staging
    Dev -->|输出纯净源码 & Manifest 索引| Staging
    QA -->|自动化测试报告| Staging

    Staging -->|Manifest ID 漏项审计| PM
    Staging -->|原子晋升锁拦截: SA签章校验| PM
    PM -->|原子化全量部署| Direction
    PM -->|原子化全量部署| Specs
    PM -->|原子化全量部署| Src
    PM -->|原子化全量部署| Reviews
    PM -->|原子化全量部署| Tests
```

---

## 2. 核心竞争力与关键技术 (Core Competencies & Key Technologies)

### 2.1 解耦式需求追溯技术 (Decoupled Traceability Technology)
- **锚点格式**: 需求文档原子化打标 `[REQ_[FEATURE]_xxx]`，FEATURE 由 PM 根据用户自然语言推断的简短大写特性词组（如 `LOGIN`, `PAYMENT`）。
- **追溯载体**: 全面废除侵入式的源码内联注释，Coder 必须产出独立的 `traceability_manifest.json` 索引单进行物理桥接。
- **物理审计拦截**: PM 内置 `AuditEngine` 静态扫描引擎，对 `design_manifest.md`（SA 产出）执行差集计算 (`PRD_IDs - Manifest_IDs`)。漏项拦截率 100%，从物理层面根治需求蒸发，同时释放 AI 编码上下文压力。

### 2.2 防幻觉审查锁 (Anti-Hallucination Lock)
- **交叉审查**: 架构师 (SA) 代理在代码合并前，被强制赋予"打假专员"职责。SA 必须拿着 `traceability_manifest.json` 去真实源码中抽查，发现 Coder 在索引单中"伪造发票（声明映射但未写真实逻辑）"则立即打回。
- **物理签章**: 评审报告末尾必须带有 `[SA_APPROVED]` 或 `[SA_REJECTED]` 物理戳。
- **原子晋升拦截**: PM 底层 `WorkflowManager.promote_release()` 执行合并前查验签章状态，缺失则物理阻断部署。

### 2.3 ReviewEngine 自动审核引擎 (v3.9.0 强化)
- **触发时机**: PM 接收子代理产出后**必须**调用 `ReviewEngine.run_review()` 自动审核，不可跳过。
- **产出物类型覆盖**: `requirements`(PRD)、`design`(设计)、`src`(代码)、`review`(评审报告)、`test`(测试报告)。
- **审核决策**:
  - `passed=True` → 继续流程
  - `passed=False, blocking=True` → **立即拦截**，生成 REWORK 指令打回子代理重做，**不得提交人类审批**
  - `passed=False, blocking=False` → 记录警告，可继续但须在汇报中告知人类
- **内部探针**: 调用 `OutputProbe` 检查产出完整性，按产出物类型执行差异化检查（如 PRD 锚点覆盖率、Manifest 存在性、测试文件结构等）。

### 2.4 物理级"全家桶"晋升机制 (Atomic Promotion Mechanism)
- **强制暂存**: 所有子代理产出强制物理隔离于 `.staging/`，严禁直接写入基线。
- **条件化晋升**:
  - **需求阶段 (`requirement`)**: 人类审批通过后**必须立刻**执行晋升，将 PRD 归档至基线（需求是后续设计的基石）。
  - **设计/编码/测试阶段**: **严禁提前晋升**，产出物继续留在 `.staging/`，直到研发全生命周期结束，由人类专家统一下达"最终晋升"指令时执行"全家桶"原子晋升。
- **原子化部署**: 将"需求文档+设计方案+核心源码+测试用例+评审报告+Manifest"六大维度资产捆绑式晋升，确保基线中每个 Commit 具备完整的研发上下文。

### 2.5 失败分类与智能重试 (Retry Dispatcher)
- **`RetryDispatcher`** 对子代理失败进行自动化分类与决策：
  1. **分类** (`retry-classify`): 识别失败类型 — `TIMEOUT`、`TRUNCATED`、`API_RATE_LIMIT`、`UNKNOWN`。
  2. **决策** (`retry-decide`): 判断是否可重试（含退避策略与最大重试次数限制），超限则不得自动重派。
  3. **重派** (`retry-prepare`): 生成带上下文的增强任务说明，通过 `sessions_spawn` 重派原 `agentId`。
  4. **升级人工** (`retry-notify`): 不可重试时生成通知（含失败历史与可选操作），**必须**让人类可见，不得静默结束。

### 2.6 子代理会话追踪与卡死检测 (Session Monitor)
- **`SessionMonitor`** 在 `.staging/session_registry.json` 中追踪所有子任务会话（SSOT）。
- **生命周期管理**: `session-register`（派发后登记）→ `session-poll`（刷新状态）→ `session-complete`/`session-fail`（收尾）。
- **卡死检测** (`session-detect-stuck`): 按角色配置阈值 — BA 10min / SA 20min / Dev·QA 40min，基于 `lastActivityAt` 判定。发现卡死则标记失败并接入 RetryDispatcher。

### 2.7 零配置、自适应云端同步 (Zero-Config Cloud Sync)
- 通过 OAuth2 Token 静默注入取代传统 SSH 密钥配置。
- **双托管商支持**: `GitHub`（通过 `GITHUB_TOKEN`）和 `GitCode`（通过 `GITCODE_TOKEN`），由 `VRT_SC_PROVIDER` 配置项切换。
- **智能路由**: 基于 `VRT_SC_NAMESPACE` + `project_name` 自动拼接远端路径。

### 2.8 质量门禁闭环 (Quality Gate Lifecycle)
- **专家硬门禁**: 人类审批记录物理写入 `approval_history.json`，在写入前流水线物理阻塞。审批是状态流转的**唯一合法依据**，由 `check` 命令查验。
- **自动流转**: 人类放行后，PM **必须**自动拉起下一阶段子代理，严禁停留在原地等待催促。

---

## 3. 子代理编排体系 (Multi-Agent Orchestration)

### 3.1 角色矩阵

| 角色 | Agent ID | 代号 | 核心职责 | 人设关键词 |
|------|----------|------|----------|-----------|
| 分析师 (BA) | `analyst-agent` | 精准侦探 | PRD 编写、需求锚点化 | 分析驱动、细节强迫症、用户同理心 |
| 架构师 (SA) | `architect-agent` | 蓝图工程师 | 系统设计、存量解剖、代码评审 | 技术精湛、严谨、前瞻性 |
| 开发者 (Coder) | `devops-agent` | 精准工匠 | 功能实现、Manifest 产出 | 代码洁癖、测试驱动、精准实现 |
| 测试师 (QA) | `devops-agent` | 精准工匠 | 验证验收、缺陷报告 | 对抗性思维、细节猎手、证据驱动 |

> **注**: Coder 与 QA 共用 `devops-agent`，通过 PM 注入的不同角色声明区分行为模式。

### 3.2 双保险人设机制 (v3.9.1 新增)

为确保子代理在执行过程中始终保持角色一致性，采用**两层人设防线**：

- **第一层 — PM 动态注入**: PM 每次 `sessions_spawn` 时，在 `task` 开头注入对应角色的行为准则（性格特质、沟通风格、行为红线、工作习惯），确保当前会话有明确的身份约束。
- **第二层 — Skill 静态底座**: 各角色 `SKILL.md` 中维护结构化人设卡片，由 OpenClaw 的 skill 加载机制自动应用，提供基础人格底座。即使脱离 PM 派发上下文也能保持角色认知。

### 3.3 强制注入约束

PM 在 `sessions_spawn` 时必须遵守以下协议：
1. **agentId 必填**: 严格按角色映射表传入（`analyst-agent`/`architect-agent`/`devops-agent`），禁止省略。
2. **模板强制**: BA/SA 任务必须包含读取对应模板文件的硬指令。
3. **人设注入**: 四个角色均须注入角色行为准则声明。
4. **语言约束**: 任务描述必须使用简体中文，文件路径必须使用绝对路径。
5. **上下文完整性**: BA 任务必须包含完整需求输入包；增量模式下 SA 任务须包含历史基线上下文。

---

## 4. 目录与文件设计

系统以 `virtual-rnd-team/` 作为物理与逻辑管理的起点。

### 4.1 顶层目录结构
| 目录/文件 | 职责描述 |
|:---|:---|
| `virtual-rnd-team/projects/` | **核心生产区**。存放各研发项目的物理隔离资产。 |
| `virtual-rnd-team/skills/` | **智能体中枢**。存放各 Agent 的逻辑定义、SKILL.md、模板文件及后端引擎代码。 |
| `virtual-rnd-team/docs/` | **系统文档区**。架构设计、部署手册、SOP 指南等。 |
| `virtual-rnd-team/archive/` | **归档区**。已关闭项目的压缩快照。 |

### 4.2 项目内部精细结构
| 路径 | 详细职责描述 |
|:---|:---|
| `.../docs/specs/` | 经评审通过的**锚点化 PRD** 基线。 |
| `.../docs/design/` | 正式的**引证式架构设计方案** 基线。 |
| `.../docs/reviews/` | CR 报告（带 `[SA_APPROVED]` 戳）基线。 |
| `.../src/` | 正式业务逻辑代码（**纯净代码，无强制打标**）。 |
| `.../tests/` | 自动化测试脚本基线。 |
| `.../.staging/` | **物理隔离暂存区**。子代理产出物的隔离空间，`.gitignore` 排除。 |

### 4.3 `.staging/` 内部结构
| 文件/目录 | 职责描述 |
|:---|:---|
| `workflow_state.json` | **项目状态机**。记录当前阶段、模式、产出物指纹、检查点等。 |
| `session_registry.json` | **子任务会话真源 (SSOT)**。记录所有子代理会话的注册、状态、重试链。 |
| `specs/` | BA 产出的 PRD 暂存。 |
| `design/` | SA 产出的设计文档暂存。 |
| `reviews/` | SA 产出的 CR 评审报告暂存。 |
| `src/` | Coder 产出的源码暂存。 |
| `tests/` | QA 产出的测试脚本暂存。 |
| `traceability_manifest.json` | Coder 产出的需求→源码映射索引（**v4.5 JSON 结构化模板**）。 |
| `design_manifest.md` | SA 产出的需求→设计映射索引。 |
| `legacy_code_anatomy.md` | 增量模式下 SA 产出的存量代码摸排报告。 |
| `approval_history.json` | 人类专家审批签名记录。 |

---

## 5. 状态机设计 (State Machine)

### 5.1 两套"阶段"用语（关键区分）

| 维度 | 取值范围 | 用途 |
|:---|:---|:---|
| `workflow_state.json` 中的 `current_phase` | `discovery` → `requirement` → `architect` → `code` → `review` → `approve` → `merge` | 工作流阶段推进 |
| `approve`/`check` 命令的 `--phase` | `discovery` \| `requirement` \| `design` \| `dev` \| `test` | 门禁阶段判定 |

> **禁止**将门禁阶段名直接抄入 `current_phase`。CLI 在 `approve` 路径内自动完成门禁阶段到工作流阶段的映射。

### 5.2 核心状态流转
```
discovery → requirement → architect → code → review → approve → merge
   ↑            ↑             ↑        ↑        ↑        ↑
 增量解剖    BA产出PRD    SA产出设计  Coder产出  SA评审   人类审批
             人类审批      人类审批    代码+Manifest
```

### 5.3 并发锁
使用 `fcntl.flock` 保护 `workflow_state.json` 的读写一致性。

---

## 6. CLI 门禁指令体系

所有操作通过 `openclaw pm` 命令驱动，PM 严禁绕过 CLI 手工操作状态文件。

### 6.1 指令全景表

| 指令 | 用途 | 所在模块 |
|:---|:---|:---|
| `init --repo [NAME] --mode [standard\|incremental]` | 项目初始化 + 远端仓库拉起 | `cli/handlers/basic.py` |
| `approve --repo [NAME] --phase [PHASE]` | 物理写入人类专家审批记录（内联 ReviewEngine 审核） | `cli/handlers/gates.py` |
| `check --repo [NAME] --phase [PHASE]` | 验证前置阶段门禁状态（Exit Code 0 = 通过） | `cli/handlers/gates.py` |
| `promote --repo [NAME]` | 原子晋升：暂存区 → 基线 | `cli/handlers/gates.py` |
| `audit --repo [NAME] --source [PRD] --target [MANIFEST]` | ID 完整性差集扫描 | `cli/handlers/gates.py` |
| `review --repo [NAME] --type [TYPE]` | ReviewEngine 自动审核 | `cli/handlers/gates.py` |
| `status --repo [NAME]` | 研发进度看板 | `cli/handlers/gates.py` |
| `phase-advance --repo [NAME] --phase [PHASE]` | 手动推进工作流阶段 | `cli/handlers/workflow_state.py` |
| `state-get --repo [NAME]` | 查询当前状态机 | `cli/handlers/workflow_state.py` |
| `state-recover --repo [NAME]` | 状态机灾难恢复 | `cli/handlers/workflow_state.py` |
| `session-register` | 注册子代理会话 | `cli/handlers/session_cmd.py` |
| `session-poll` | 刷新会话状态 | `cli/handlers/session_cmd.py` |
| `session-complete` | 标记会话完成 | `cli/handlers/session_cmd.py` |
| `session-fail` | 标记会话失败 | `cli/handlers/session_cmd.py` |
| `session-detect-stuck` | 卡死检测 | `cli/handlers/session_cmd.py` |
| `retry-classify` | 失败分类 | `cli/handlers/retry_cmd.py` |
| `retry-decide` | 重试决策 | `cli/handlers/retry_cmd.py` |
| `retry-prepare` | 生成增强任务 | `cli/handlers/retry_cmd.py` |
| `retry-notify` | 人工升级通知 | `cli/handlers/retry_cmd.py` |

---

## 7. 后端引擎架构

### 7.1 核心模块清单

| 模块 | 类 | 职责 |
|:---|:---|:---|
| `workflow.py` | `WorkflowManager` | 状态机管理、产出物提交、专家审批校验、云端同步、原子晋升 |
| `workflow_reliability.py` | `WorkflowReliabilityMixin` | 工作流可靠性基础 Mixin |
| `review_engine.py` | `ReviewEngine` | 自动审核引擎（按产出物类型差异化检查） |
| `review_engine.py` | `OutputProbe` | 产出物物理完整性探测 |
| `audit.py` | `AuditEngine` | ID 完整性差集扫描（PRD 锚点 ↔ Manifest 锚点） |
| `session_monitor.py` | `SessionMonitor` | 子代理会话生命周期管理、卡死检测 |
| `retry_dispatcher.py` | `RetryDispatcher` | 失败分类、退避决策、增强任务生成、人工通知 |
| `healer.py` | `SelfHealer` | 目录自动修复、状态机灾难重建（含 `.gitkeep` 防空目录被清理） |
| `intelligence.py` | `IntelligenceEngine` | 需求智能分析、LLM 辅助判断、设计检查清单生成 |
| `probe.py` | `OutputProbe` | 各类产出物（PRD/设计/代码/评审报告/测试）的结构化探测 |

### 7.2 云端连接器

| 模块 | 职责 |
|:---|:---|
| `connectors/github.py` | GitHub API 交互（Token 认证、仓库创建、推送） |
| `connectors/gitcode.py` | GitCode API 交互（OAuth2 认证、仓库创建、推送） |

---

## 8. 端到端质量门禁生命周期 (E2E Quality Gate Lifecycle)

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  1.暂存产出  │───→│ 2.PM物理核实 │───→│ 3.RE自动审核 │───→│ 4.SA代码评审 │───→│ 5.人类审批   │
│  (.staging/) │    │  (ls/read)  │    │ (ReviewEngine)│   │   (CR)      │    │ (Hard Gate) │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                                                                                            │
               ┌────────────────────────────────────────────────────────────────────────────┘
               │
               ▼
        ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
        │ 6.落锁记录   │───→│ 7.强制验锁   │───→│ 8.条件化晋升 │
        │ (approve)   │    │  (check)    │    │  (promote)  │
        └─────────────┘    └─────────────┘    └─────────────┘
                                                  │
                                       ┌──────────┴──────────┐
                                       │                     │
                                       ▼                     ▼
                                requirement阶段          其他阶段
                                立即晋升PRD              保持暂存，等待
                                至基线                   最终原子晋升指令
```

**关键规则**:
- **步骤 3 失败且 blocking=True**: 生成 REWORK 指令打回子代理，**不得**提交人类审批。
- **步骤 5 人类审批**: 是状态流转的**唯一合法依据**，PM 严禁私自解析文件推进流转。
- **步骤 8 后自动流转**: 记录状态后 PM 必须立刻 `sessions_spawn` 下一阶段子代理。

---

## 9. 双模研发策略 (Dual-Mode Development)

| 维度 | Standard 模式 | Incremental 模式 |
|:---|:---|:---|
| 适用场景 | 全新项目 | 存量项目增量开发 |
| 触发条件 | 目录为空或无业务资产 | 目录含 `.git` 或业务代码 |
| 初始化命令 | `init --mode standard` | `init --mode incremental` |
| 额外步骤 | 无 | PM 必须先指派 SA 执行存量代码解剖，产出 `legacy_code_anatomy.md` |
| 上下文级联 | BA 直接从需求输入包开始 | BA 必须将解剖报告作为核心输入，确保新需求与老逻辑兼容 |
| 文档探针 | — | PM 派发解剖前须检查 `docs/specs/` 和 `docs/design/` 是否有历史基线文档，存在则注入为上下文 |

---

## 10. 技术栈与安全

- **运行时**: Python 3.11+，通过 `openclaw pm` CLI 入口调用 (`src/main.py`)
- **并发锁**: `fcntl.flock` 保护状态机文件
- **环境隔离**: 进程级沙箱 + 独立物理项目空间
- **GitOps 防篡改**: 基于 Git 原生状态机确保代码基线不受污染，`.staging/` 通过 `.gitignore` 排除
- **目录持久化**: 空目录注入 `.gitkeep` 占位符，防止 `git clean -fd` 回滚时被无声抹除
- **环境变量**: `VRT_WORKSPACE_ROOT`、`VRT_SC_PROVIDER`、`VRT_SC_NAMESPACE`、`GITHUB_TOKEN`、`GITCODE_TOKEN`

---
**版本**: v3.9.1 (Smart-Core + Persona Injection)
**签发人**: 老K经理 (Manager Old K)
**签发时间**: 2026-04-02
