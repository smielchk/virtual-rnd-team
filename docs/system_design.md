# 虚拟研发团队系统设计方案 (全量详细设计 v3.8.0 Hardened)

## 1. 整体架构方案

### 1.1 架构愿景
本方案构建了一个基于多智能体（Multi-Agent）协作的闭环研发环境。核心设计理念是**“路径即基准，指纹即契约，隔离即安全”**。通过物理路径硬化、原子化全量部署以及既有项目增量扫描机制，确保 AI 代理在端到端研发过程中产生的任何资产均可溯源、可校验、无损耗。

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
        SA --> DesignPatch[补丁化架构审计逻辑]
        Dev --> CodeCitation[代码级需求引证]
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
    SA -->|输出引证式方案| Staging
    Dev -->|输出带注释源码| Staging
    QA -->|输出引证式报告| Staging

    Staging -->|哈希指纹校验 + ID 审计| PM
    PM -->|原子化全量部署| Direction
    PM -->|原子化全量部署| Specs
    PM -->|原子化全量部署| Src
    PM -->|原子化全量部署| Reviews
    PM -->|原子化全量部署| Tests
```

---

## 2. 核心竞争力与关键技术 (Core Competencies & Key Technologies)

本方案不仅是简单的 Agent 堆砌，而是一套深度的 **“硬化研发协议 (Hardened R&D Protocol)”**。以下是支撑本系统技术竞争力的五大核心技术支柱：

### 2.1 引证式需求追溯技术 (Anchored Traceability Technology)
*   **技术实现**：系统强制要求需求文档原子化打标 (`[REQ_xxx]`)。架构师与开发者必须在 SQL、API 及函数注释中进行“引证式”回填。
*   **物理审计拦截**：PM 内置静态扫描引擎，在全家桶晋升前执行正则表达式匹配，计算需求 ID 的覆盖率。**漏项拦截率 100%**，从物理层面根治了需求在流转过程中的“无声蒸发”。

### 2.2 物理级“全家桶”晋升机制 (Atomic Promotion Mechanism)
*   **技术实现**：所有子代理产出强制物理隔离于 `.staging/`。
*   **原子化部署**：通过指纹校验技术，将“需求文档+设计方案+核心源码+测试用例+评审报告”五个维度的资产进行捆绑式晋升。此举保证了基线仓库中的每一个 Commit 都具备完整的研发上下文，实现了真正意义上的“资产原子性”。

### 2.3 零配置、自适应云端同步 (Zero-Config Cloud Sync)
*   **技术实现**：通过 **OAuth2 静默注入** 取代传统 SSH 秘钥配置。
*   **智能路由**：基于 `namespace` + `project_name` 的自动拼接逻辑，实现从“本地项目”到“云端路径”的无缝映射。
*   **竞争优势**：解决了跨环境部署时的鉴权与路径痛点，实现真正的**跨环境开箱即用**。

### 2.4 沟通与反馈硬协议 (Communication Hard-Protocol)
*   **技术实现**：强制 PM 执行 **“结论先行 (Conclusion-First)”** 逻辑。一旦接收到子代理回执，必须在 10s 内同步核心结论（Pass/Fail）。
*   **核查透明化**：长时核查任务转为“后台异步+中途播报”模式，物理消除了多 Agent 协作中的“反馈真空期”，极大提升了人类专家的掌控感。

### 2.5 质量门禁闭环 (Quality Gate Lifecycle)
*   **技术实现**：建立 **“双专家交叉审计”** 机制。Dev 产出后，系统强制指派 SA 执行 CR (Code Review)，指派 QA 执行带引证的集成测试。
*   **回归守卫**：QA 在执行新功能测试前，必须自动运行已有的全量 Test Suite，物理拦截 Bug 进入基线。

### 2.6 双模研发架构与追溯索引单 (Dual-Mode & Traceability Manifest) —— [NEW v3.6.1+]
*   **立项模式分叉**：系统支持 `standard` (新研发) 与 `incremental` (增量开发) 两种物理模式，通过 `workflow_state.json` 实现逻辑隔离。
*   **影子引证技术**：在增量模式下，引入 **“追溯索引单 (Traceability Manifest)”**。开发人员无需污染老代码，只需在 `manifest.md` 中记录需求 ID 与代码改动的映射关系。
*   **动态审计路由**：PM 审计引擎根据项目模式自动切换目标：标准模式扫描源码，增量模式扫描索引单，确保追溯红线在老项目中依然物理有效。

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
| **生产源码** | `.../src/` 存储正式业务逻辑代码，包含**需求引证注释**。 |
| **测试套件** | `.../tests/` 存储自动化测试脚本及**引证式回归用例**。 |
| **暂存区** | `.../.staging/` **物理隔离核心**。隐藏目录，不进入远程代码仓。 |

---

## 4. 技术栈与安全

- **并发锁**：使用 `fcntl.flock` 保护项目状态机。
- **环境隔离**：进程级沙箱 + 独立物理项目空间。
- **指纹校验**：全量资产基于 SHA-256 进行哈希校验。

---
**版本**: 3.8.6 (增量方案硬化版)
**签发人**: 老K经理 (Manager Old K)
