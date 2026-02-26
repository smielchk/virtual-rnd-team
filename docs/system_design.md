# 虚拟研发团队系统设计方案 (全量详细设计 v3.7.2)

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

    subgraph "项目工作区 (Absolute Project Root)"
        Direction[docs/design]
        Specs[docs/specs]
        Reviews[docs/reviews]
        Src[src]
        Tests[tests]
        Staging[.staging]
    end

    BA -->|输出 PRD| Staging
    SA -->|输出方案/基线扫描| Staging
    Dev -->|输出全量源码| Staging
    QA -->|输出脚本/回归报告| Staging

    Staging -->|哈希指纹校验| PM
    PM -->|原子化全量部署| Direction
    PM -->|原子化全量部署| Specs
    PM -->|原子化全量部署| Src
    PM -->|原子化全量部署| Reviews
    PM -->|原子化全量部署| Tests
```

---

## 2. 详细设计规范

### 2.1 物理路径硬化与解耦
所有文件操作必须锚定在以下基于环境变量的绝对路径下：
- **项目根目录**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/`

### 2.2 强制暂存机制与原子提交 (Anti-Blackhole)
1. **暂存期**：子代理严禁直接写入基线。所有产出（含中间过程件）必须先写入 `.staging/`。
2. **指纹期**：系统自动计算内容的 **SHA-256** 哈希值，生成侧车文件。
3. **验证期**：部署前强制核对“哈希一致性+CR结果+QA回归结果”。
4. **原子化部署 (Atomic Promotion)**：一键将整个交付包（源码、测试、文档、报告）按类型分发至基线目录，杜绝漏项。

### 2.3 增量开发支持 (Incremental R&D)
- **基线扫描**：接管已有代码的项目，强制执行 `Scan_System_Baseline` 任务。
- **上下文感知**：现有 `src/` 代码作为 SA 和 Dev 任务的强制上下文注入，确保新旧逻辑无缝集成。
- **回归网关**：QA 必须包含全量回归测试报告。

---

## 3. 目录与文件设计

系统以 `virtual-rnd-team/` 作为物理与逻辑管理的起点。

### 3.1 顶层目录大图
| 目录/文件 | 展开一级说明 | 职责描述 |
| :--- | :--- | :--- |
| `virtual-rnd-team/projects/` | `[project-id]/` | **核心生产区**。存放各个研发项目的物理隔离资产（详见 3.2 节）。 |
| `virtual-rnd-team/skills/` | `analyst-agent/`, `architect-agent/`, `project-manager/`, `devops-agent/` | **智能体中枢**。存放各 Agent 的逻辑定义、执行脚本及私有配置文件。 |
| `virtual-rnd-team/docs/` | `system_design.md`, `user_manual.md` | **系统文档区**。存放虚拟团队的架构宪法、操作手册及技术标准。 |
| `virtual-rnd-team/archive/` | `[closed-project].zip` | **历史归档区**。存放已结项或清理后的项目快照数据。 |
| `virtual-rnd-team/README.md` | - | **项目总纲**。包含团队愿景、核心协议及快速上手实战指令。 |
| `virtual-rnd-team/DEPLOY.md` | - | **部署指南**。定义环境依赖、密钥管理及环境变量配置规范。 |

### 3.2 项目内部精细结构 (Anatomy)
| 目录/文件 | 相对物理路径 (基于项目根目录) | 详细职责描述 |
| :--- | :--- | :--- |
| **需求规格** | `.../docs/specs/` | 存储经评审通过的正式 PRD (`*_spec.md`)。 |
| **方案设计** | `.../docs/design/` | 存储正式的架构设计、API 规格以及基线架构图。 |
| **评审历史** | `.../docs/reviews/` | 质量审计点。存储 `history_*.md` 及正式的 CR/QA 报告。 |
| **生产源码** | `.../src/` | 存储正式业务逻辑代码，仅存放经原子化部署后的受控资产。 |
| **测试套件** | `.../tests/` | 存储自动化测试脚本及回归用例。 |
| **暂存区** | `.../.staging/` | **物理隔离核心（仅限本地）**。隐藏目录，存放待审资产、指纹文件及状态机文件。该目录通过 `.gitignore` 过滤，不进入远程代码仓。 |
| **自述文档** | `.../README.md` | 项目级 README，描述本项目模块功能及运行/测试指引。 |

---

## 4. 技术栈与安全

- **并发锁**：使用 `fcntl.flock` (LOCK_EX) 保护项目状态机，支持多代理并发操作。
- **环境隔离**：进程级沙箱 + 独立物理项目空间。
- **知识留存**：评审历史随档化，解决 Agent 长期记忆断档问题。

---
**版本**: 3.7.2 (路径对齐增强版)
**签发人**: 老K经理 (Manager Old K)
