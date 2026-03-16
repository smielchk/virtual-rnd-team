# 虚拟研发团队系统设计方案 (全量详细设计 v3.8.0 Smart-Core)

## 1. 整体架构方案

### 1.1 架构愿景
本方案构建了一个基于多智能体（Multi-Agent）协作的闭环研发环境。核心设计理念是**“路径即基准，解耦即效率，隔离即安全”**。通过物理路径硬化、原子化全量部署以及既有项目增量扫描机制，确保 AI 代理在端到端研发过程中产生的任何资产均可溯源、可校验、无损耗。

### 1.2 逻辑架构图 (Mermaid)
```mermaid
graph TD
    User[段博/人类专家] -->|指令/决策| PM[项目经理老K]
    
    subgraph "管理层 (Command & Control)"
        PM -->|派生任务| BA[分析师代理]
        PM -->|派生任务| SA[架构师代理]
        PM -->|派生任务| Dev[开发工程师代理]
        PM -->|派生任务| QA[测试工程师代理]
    end

    subgraph "核心质量协议 (Core Protocols)"
        BA --> Anchoring[引证式需求追溯协议]
        SA --> DesignPatch[防幻觉交叉审查锁]
        Dev --> CodeCitation[解耦式追踪索引单 Manifest]
        PM --> CommProtocol[沟通与反馈协议]
        PM --> AuditEngine[ID 完整性扫描引擎]
    end

    subgraph "项目工作区 (Absolute Project Root)"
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
    QA -->|沙盒环境测试报告| Staging

    Staging -->|Manifest ID 漏项审计| PM
    Staging -->|原子晋升锁拦截 (SA签章校验)| PM
    PM -->|原子化全量部署| Direction
    PM -->|原子化全量部署| Specs
    PM -->|原子化全量部署| Src
    PM -->|原子化全量部署| Reviews
    PM -->|原子化全量部署| Tests
```

---

## 2. 核心竞争力与关键技术 (Core Competencies & Key Technologies)

### 2.1 解耦式需求追溯技术 (Decoupled Traceability Technology)
*   **技术实现**：系统强制要求需求文档原子化打标 (`[REQ_xxx]`)。全面废除侵入式的源码内联注释，开发者 (Coder) 必须产出独立的 `traceability_manifest.md` 索引单进行物理桥接。
*   **物理审计拦截**：PM 内置静态扫描引擎，仅对 Manifest 索引单执行差集计算 (`PRD_IDs - Manifest_IDs`)。漏项拦截率 100%，从物理层面根治了需求蒸发，同时释放 AI 编码的上下文压力。

### 2.2 防幻觉审查锁 (Anti-Hallucination Lock)
*   **技术实现**：架构师 (SA) 代理在代码合并前，被强制赋予“打假专员”职责。
*   **交叉审查**：SA 必须拿着 Manifest 索引单去真实源码中进行抽查。一旦发现 Coder 在索引单中“伪造发票（即声明了映射但未写真实逻辑）”，立即打回。
*   **原子晋升拦截**：PM 底层脚本执行合并前，必须查验 SA 评审报告末尾是否带有 `[SA_APPROVED]` 的物理戳，否则抛出致命错误物理阻断部署。

### 2.3 物理级“全家桶”晋升机制 (Atomic Promotion Mechanism)
*   **技术实现**：所有子代理产出强制物理隔离于 `.staging/`。
*   **原子化部署**：通过内存级哈希与 Git 原生防篡改机制，将“需求文档+设计方案+核心源码+测试用例+评审报告+Manifest”六大维度的资产进行捆绑式晋升，确保基线中的每个 Commit 具备完整的研发上下文。

### 2.4 零配置、自适应云端同步 (Zero-Config Cloud Sync)
*   **技术实现**：通过 **OAuth2 静默注入** 取代传统 SSH 秘钥配置。
*   **智能路由**：基于 `namespace` + `project_name` 的自动拼接逻辑，实现从“本地项目”到“云端路径”的无缝映射。

### 2.5 质量门禁闭环 (Quality Gate Lifecycle)
*   **测试沙盒 (QA Sandbox)**：QA 代理在执行验证前，必须构建独立沙盒 `.staging/qa_sandbox/`，并 Overlay 叠加修改后的代码运行测试用例，保证基线零污染。
*   **专家硬门禁**：在 `workflow_state.json` 写入人类专家 `APPROVED` 记录前，流水线物理阻塞。

---

## 3. 目录与文件设计

系统以 `virtual-rnd-team/` 作为物理与逻辑管理的起点。

### 3.1 顶层目录大图
| 目录/文件 | 职责描述 |
| :--- | :--- |
| `virtual-rnd-team/projects/` | **核心生产区**。存放各个研发项目的物理隔离资产。 |
| `virtual-rnd-team/skills/` | **智能体中枢**。存放各 Agent 的逻辑定义、执行脚本及私有配置文件。 |
| `virtual-rnd-team/docs/` | **系统文档区**。存放虚拟团队的架构宪法、操作手册及技术标准。 |
| `virtual-rnd-team/README.md` | **项目总纲**。包含团队愿景、核心协议及快速上手实战指令。 |

### 3.2 项目内部精细结构 (Anatomy)
| 目录/文件 | 详细职责描述 |
| :--- | :--- |
| **需求规格** | `.../docs/specs/` 存储经评审通过的**锚点化 PRD**。 |
| **方案设计** | `.../docs/design/` 存储正式的**引证式架构设计方案**。 |
| **生产源码** | `.../src/` 存储正式业务逻辑代码（**纯净代码，无强制打标**）。 |
| **审查与追溯**| `.../docs/reviews/` 存储 CR 报告（带 `[SA_APPROVED]` 戳）及 `traceability_manifest.md`。 |
| **测试套件** | `.../tests/` 存储自动化测试脚本。 |
| **暂存区** | `.../.staging/` **物理隔离核心**。隐藏目录，不进入远程代码仓。 |

---

## 4. 技术栈与安全

- **并发锁**：使用 `fcntl.flock` 保护项目状态机。
- **环境隔离**：进程级沙箱 + 独立物理项目空间。
- **GitOps 防篡改**：抛弃繁琐的侧车指纹文件，基于 Git 原生状态机确保代码基线不受污染。

---
**版本**: v3.8.0 (Smart-Core Decoupled Traceability)
**签发人**: 老K经理 (Manager Old K)
