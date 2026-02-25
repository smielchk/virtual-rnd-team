# Virtual R&D Team - System Design Document (v1.0)

## 1. 架构总览 (Architecture Overview)

本系统是一个基于 **Multi-Agent System (MAS)** 架构的端到端研发流水线。它通过角色解耦（PM, BA, SA, Dev, QA）和标准化交付物，实现了从自然语言意图到高质量代码入库的自动化流转。

### 1.1 拓扑架构图 (Topology Diagram)

```mermaid
graph TD
    User((大老板 / User)) -->|自然语言指令| PM[项目经理 Agent - 老K]
    
    subgraph 决策与协调层 (Control Plane)
        PM -->|spawn| BA[需求分析 Agent]
        PM -->|spawn| SA[系统架构 Agent]
        PM -->|Issue管理| IssueTracker[(GitCode / GitHub)]
    end
    
    subgraph 执行与质量层 (Data Plane)
        PM -->|spawn| Dev[开发工程师 Agent]
        Dev -->|提交代码| GitRepo{代码仓库}
        Dev -->|请求评审| SA
        SA -->|Code Review| Dev
        SA -->|PASS| QA[测试工程师 Agent]
        QA -->|执行测试| GitRepo
        QA -->|反馈结果| PM
    end
    
    subgraph 共享上下文 (Shared Context)
        Workspace[(共享工作区 / Filesystem)]
        BA -.->|写入 PRD| Workspace
        SA -.->|写入 Design| Workspace
        Dev -.->|读取 Design| Workspace
        PM -.->|读取所有| Workspace
    end
```

### 1.2 核心组件 (Core Components)

1.  **Orchestrator (PM)**: 核心大脑，负责上下文注入、子任务分发、以及阶段门控（Quality Gates）。
2.  **Specialized Agents**:
    *   **Analyst**: 专注需求建模。
    *   **Architect**: 专注白盒设计与 CR。
    *   **Devops (Coder/Tester)**: 提供统一的工程底座（AI-IDE, Git Ops）。
3.  **Connectivity Layer**: 屏蔽 GitCode (v5) 与 GitHub API 差异的适配器。

---

## 2. 详细设计 (Detailed Design)

### 2.1 多 Agent 协同协议 (SOP v3.2+)

系统采用 **“星型拓扑”** 通信，并遵循以下韧性与核验标准：

1.  **Context Injection**: PM 在 `spawn` 子 Agent 时，强制注入项目根上下文（如 `DEPLOY.md`, `requirements.md`）。
2.  **Asynchronous Handover & Physical Handshake**: Agent 之间通过文件系统进行交付。任务返回前必须声明产出的物理文件路径清单。
3.  **Resilience (API Failover)**: 遇到 `429 (Quota Exhausted)` 错误时，Agent 必须自动执行模型降级策略（如切换至轻量级模型），并在重试失败后主动抛出异常信号，严禁静默结束。
4.  **The Old K Rule (Verification)**: 主代理作为最终质量门槛，在接收子代理汇报后，必须物理核验文件是否存在且内容非空，确保产出物真实入库。
5.  **State Persistence**: 项目状态实时固化在 Git Issues 中，确保即便会话中断，进度依然可追溯。

---

## 2.2 质量门禁 (Quality Gates) 设计

这是本系统的核心亮点：
*   **BA-SA 门禁**: Architect 必须校验 PRD 中的 Acceptance Criteria 完备性。
*   **Dev-QA 门禁 (CR)**: 引入 **Architect Review 循环**。Dev 提交 PR 后，PM 唤醒 SA 进行白盒审计。
    *   *逻辑*: SA 对比 `src/` 代码与 `docs/design/` 的一致性。
    *   *闭环*: 失败则自动触发 Dev 重修，直到通过。

---

## 3. 目录与文件设计 (Filesystem Design v3.2+)

为了实现资产隔离与产研一体化，系统采用以下物理结构：

```text
virtual-rnd-team/
├── skills/                  # 【核心框架】Agent 技能原子库
│   ├── project-manager/     # PM 引擎 (含 healer.py, workflow.py)
│   ├── analyst-agent/       # BA 需求专家
│   ├── architect-agent/     # SA 架构专家
│   └── devops-agent/        # 工程底座 (Coder/Tester)
├── docs/                    # 【核心框架】团队制度、SOP 与用户手册
├── projects/                # 【业务资产】活跃研发项目 (已设为 .gitignore)
│   └── <project_name>/
│       ├── docs/
│       │   ├── requirements/# PRD 存放处
│       │   ├── architecture/# DDL, API 规格, 系统设计
│       │   └── meetings/    # 评审纪要
│       ├── src/             # 业务源码
│       └── tests/           # 自动化测试用例
├── archive/                 # 【业务资产】历史项目归档 (已设为 .gitignore)
└── README.md                # 团队门户与快速上手指引
```

---

## 4. 技术栈 (Tech Stack)

*   **Platform**: OpenClaw Agent Framework.
*   **Language**: Python 3.11+.
*   **Infrastructure**: GitHub / GitCode (API v5).
*   **AI Engine**: GPT-4o / Gemini Pro / DeepSeek (OpenAI 兼容接口).
*   **Tools**: `opencode` (AI-IDE), `gh` CLI, `pytest`.
