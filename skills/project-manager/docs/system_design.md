# Project Manager Skill v3.8.0 - System Design Document (SDD)

## 1. 架构设计 (Architecture Design)

本系统采用 **模块化 CLI 架构 (Modular CLI Architecture)**，以 Python 为核心语言，通过 `argparse` 分发指令。V3.8.0 版本引入了 **虚拟研发团队 (Virtual R&D Team, VRT)** 编排引擎，支持多智能体协作与全链路需求追溯。

### 1.1 系统架构图 (Architecture Diagram)

```mermaid
graph TD
    User[用户 / 聊天界面] -->|指令| Entry[main.py (CLI入口)]
    
    subgraph 核心调度层 (Orchestration Layer)
        Entry --> VRTMgr[虚拟团队管理器 (VRTManager)]
        Entry --> PhaseMgr[阶段管理器 (PhaseManager)]
        Entry --> ArtifactCollector[产出物收集器 (ArtifactCollector)]
    end
    
    subgraph 虚拟专家层 (Virtual Expert Agents)
        VRTMgr --> BA[分析师 Agent (Analyst)]
        VRTMgr --> SA[架构师 Agent (Architect)]
        VRTMgr --> Dev[开发者 Agent (Dev/Coder)]
        VRTMgr --> QA[测试工程师 Agent (QA)]
    end
    
    subgraph 质量门禁与协议 (Quality Gates & Protocols)
        BA --> Anchoring[需求锚点协议 (Anchoring)]
        SA --> CR[代码评审协议 (Code Review)]
        QA --> Regression[回归测试协议 (Regression)]
        VRTMgr --> CommProtocol[沟通与反馈协议 (Communication)]
        VRTMgr --> Audit[双向锚点审计引擎 (Audit Engine)]
    end
    
    subgraph 连接器层 (Connectors)
        PhaseMgr --> GitConnector[Git/GitHub/GitCode 连接器]
        GitConnector -->|执行| Git_CLI[Git / gh / GitCode API]
    end
    
    subgraph 数据与存储层 (Data & Storage)
        VRTMgr --> TeamConf[data/team.json (团队配置)]
        ArtifactCollector --> Staging[.staging/ (暂存区)]
        Staging --> Baseline[Production Baseline (基线)]
    end
```

### 1.2 目录结构 (Directory Structure)

```
skills/project-manager/
├── src/
│   ├── main.py              # 统一入口 (CLI Dispatcher)
│   ├── core/                # 核心业务逻辑
│   │   ├── workflow.py      # VRT 多智能体编排工作流
│   │   ├── collector.py     # 产出物指纹校验与全家桶晋升
│   │   └── audit.py         # 需求锚点 ID 完整性自动化扫描 (v3.8.0 增强)
├── docs/                    # 系统文档
│   ├── system_design.md     # 系统设计 (本文档)
│   └── user_manual.md       # 用户手册 (v3.8.0)
└── data/                    # 配置文件
    ├── config.json          # 系统配置 (LLM Key, Provider)
    └── team.json            # 虚拟团队角色与技能定义
```

---

## 2. 核心机制设计 (Core Mechanisms)

### 2.1 需求锚点化与全链路追溯 (Requirement Anchoring & Traceability)
这是 V3.8.0 的核心硬化特性，确保需求在流转中不丢失，实现 **“需求 -> 设计 -> 代码 -> 测试”** 的物理对齐。
*   **需求锚点 (REQ_ID)**：BA 在编写 PRD 时，必须为每个逻辑点分配唯一 ID（如 `[REQ_CUST_001]`）。
*   **引证式设计 (Design Citation)**：SA 在 SQL 字段和 API 逻辑中必须显式标注引证的 `REQ_ID`。
*   **引证式代码 (Code Citation)**：Dev 在实现函数时必须在注释中同步 ID（如 `# [REQ_CUST_001]`）。
*   **引证式测试 (Anchored Testing)**：QA 在编写集成测试用例时，需针对关键 REQ_ID 进行断言。
*   **自动化审计 (Audit Engine)**：PM 执行 `audit.py` 脚本，物理扫描 PRD、设计与源码中的 ID 覆盖率。**漏项自动拦截。**

### 2.2 沟通与反馈协议 (Communication & Feedback Protocol)
消除“黑盒”研发，实现过程透明化，解决“PM 静默核查”导致的反馈断档。
*   **结论先行 (Conclusion First)**：PM 接收子代理回执后，必须在 10s 内同步核心结论（Pass/Fail）及物理路径。
*   **核查透明化 (Audit Transparency)**：长时核查（如 CR）必须公开核查逻辑点，并保持状态刷新。
*   **拒绝暗盒**：拦截原因必须公开，并附带明确的重工 (Rework) 指令。

### 2.3 强制暂存与全家桶晋升 (Staging & Promotion)
*   **暂存隔离 (.staging/)**：所有初始产出严禁进入基线，必须首先物理落盘于 `.staging/` 目录。
*   **全家桶核对**：晋升前强制核对“PRD + 设计 + 源码 + 测试 + 评审报告”完整性。
*   **原子化晋升 (Promote All)**：只有当上述全量资产 [PASS] 后，PM 才执行一键晋升，确保基线版本的原子性。

---

## 3. 核心竞争力与关键技术 (Core Competencies & Key Technologies)

本方案不仅是简单的 Agent 堆砌，而是一套深度的 **“硬化研发协议 (Hardened R&D Protocol)”**。以下是支撑本系统技术竞争力的五大核心技术支柱：

### 3.1 引证式需求追溯技术 (Anchored Traceability Technology)
**技术痛点**：传统多 Agent 开发中，需求在 PRD -> Design -> Code 的流转过程中极易发生“无声蒸发”或“理解偏差”。
**技术实现**：
*   **双向锚点审计 (Twin-Anchor Audit)**：系统强制 BA 对 PRD 进行原子化打标 (`[REQ_xxx]`)。架构师与开发者必须在 SQL、API 及函数注释中进行“引证式”回填。
*   **物理 ID 扫描拦截 (ID Integrity Scanner)**：PM 内置静态扫描引擎，在全家桶晋升前执行正则表达式匹配，计算 `PRD_IDs - Code_IDs` 的差集。**漏项拦截率 100%**，确保代码不超越需求，也不遗漏需求。

### 3.2 物理级“全家桶”晋升机制 (Atomic Promotion Mechanism)
**技术痛点**：子代理工作空间隔离（Staging）导致交付件零散，手工合并易漏掉 SQL 脚本或测试用例。
**技术实现**：
*   **暂存隔离 (.staging/)**：所有初始产出强制物理隔离，严禁直接进入基线。
*   **原子化一键合并 (Promote-All)**：通过指纹校验技术，将“需求文档+设计方案+核心源码+测试用例+评审报告”五个维度的资产进行捆绑式晋升。此举保证了基线仓库中的每一个 Commit 都包含了完整的研发全家桶。

### 3.3 零配置、自适应云端同步 (Zero-Config Cloud Sync)
**技术痛点**：跨环境部署时，由于 SSH 秘钥、Namespace 或路径不一致导致同步失败。
**技术实现**：
*   **OAuth2 静默注入 (OAuth2 Silent Injection)**：PM 自动从 `.env` 提取 Token 并动态拼接带鉴权的远端 URL (`https://oauth2:<TOKEN>@host/ns/repo.git`)。
*   **智能命名空间路由 (Auto-Namespace Routing)**：基于 `config.json` 的 Namespace 自动补全逻辑，实现从“项目名”到“云端路径”的无缝映射，实现真正的**跨环境开箱即用**。

### 3.4 沟通与反馈硬协议 (Communication Hard-Protocol)
**技术痛点**：Agent 内部核查时间长，人类专家处于“信息黑盒”状态，体验极差。
**技术实现**：
*   **结论先行逻辑 (Conclusion-First)**：强制 PM 在收到回执后的 10s 内输出初步结论，将长时核查任务转为“后台异步+中途播报”模式。
*   **核查透明化 (Audit Transparency)**：通过状态百分比刷新，将原本不可见的子代理博弈过程物理呈报，极大提升了研发过程的可观测性。

### 3.5 质量门禁闭环 (Quality Gate Lifecycle)
**技术痛点**：代码提交后缺乏严格审计，导致 Bug 流入主基线。
**技术实现**：
*   **双专家交叉审计 (Cross-Expert Review)**：Dev 产出后，系统强制指派 SA 执行 CR，QA 执行集成测试。
*   **回归守卫 (Regression Guard)**：QA 在执行新功能测试前，必须自动运行已有的全量 Test Suite。

---

## 4. 虚拟研发团队 (VRT) 协同流 (Data Flow)

### 3.1 研发闭环全景 (R&D Loop)

1.  **Requirement (BA)**: 产出 `v2_prd_anchored.md` -> 存入 `.staging/specs/`。
2.  **Design (SA)**: 读 PRD -> 产出 `v2_design_patched.md` (带引证) -> 存入 `.staging/design/`。
3.  **Audit (PM)**: 运行 `audit.py` 检查设计对需求的 ID 覆盖率 -> [PASS]。
4.  **Dev (Coder)**: 读设计 -> 实现 `src/` (带 ID 引证注释) -> 存入 `.staging/src/`。
5.  **Audit (PM)**: 执行代码级 ID 扫描，拦截需求漏项（如逻辑删除、审计追踪等）。
6.  **Review (SA)**: 执行 CR -> 产出 `cr_report.md` -> 存入 `.staging/reviews/`。
7.  **Test (QA)**: 编写 `tests/` (引证式断言) -> 运行 `pytest` -> 产出 `qa_report.md` -> [PASS]。
8.  **Promotion (PM)**: 执行 `promote_all_verified` -> 物理移动至基线 -> `git push`。

---

## 4. 关键技术详解 (Key Technologies)

### 4.1 物理路径卫士 (Path Guard)
为了解决子代理工作空间隔离导致的“盲目设计”问题，PM 在派发任务时执行 **显式路径注入**：
*   注入 `${VRT_WORKSPACE_ROOT}` 绝对路径。
*   派生前执行 `ls -l` 物理校验上下文文件是否存在。

### 4.2 需求完整性扫描器 (Traceability Scanner)
基于正则表达式实现的自动化审计引擎：
*   **Regex**: `\[REQ_[A-Z]+_[0-9]{3}\]`。
*   **逻辑**: 提取各阶段文件中的 ID 集合，执行差集运算。
*   **集成**: 挂载于 `promote` 动作的前置钩子中，实现“漏项禁推”。

---

## 5. 接口与指令集 (Commands)

| 指令 | 描述 | v3.8.0 增强点 |
| :--- | :--- | :--- |
| `init` | 初始化项目空间 | 自动创建 `.staging/` 及 `.gitignore` 保护。 |
| `spawn` | 派生子代理任务 | 支持绝对路径注入、上下文锁定及模型强制覆盖。 |
| `audit` | 需求 ID 完整性扫描 | 物理对比 PRD、设计、代码中的 ID 覆盖率，输出差异报告。 |
| `promote` | 全家桶晋升 | 增加 RTM (需求追踪) 强制校验。 |
| `status` | 团队与项目状态 | 增加“需求引证进度”与“沟通协议心跳”展示。 |
