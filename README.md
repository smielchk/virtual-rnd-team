# 🏗️ OpenClaw 虚拟研发团队 (Virtual R&D Team)

这是一个基于 OpenClaw 平台、由多 Agent 协同工作的端到端智能软件开发方案。遵循 **v3.9.0 Smart-Core (Decoupled Traceability)** 架构，通过**解耦式需求追溯**、**防幻觉审查锁**以及**人类专家硬门禁**，实现高可靠、工业级的自动化研发。

## 🌟 核心价值
*   **物理隔离 (Strict Staging)**：所有产出先入 `.staging` 暂存区，通过原子晋升锁拦截污染，保障基线绝对纯净。
*   **解耦追溯 (Decoupled Traceability)**：废除侵入式的源码内联注释。通过独立的 `traceability_manifest.json` 物理桥接需求与代码，100% 释放 AI 编码算力。
*   **防幻觉审查 (Anti-Hallucination Lock)**：架构师 (SA) 强制执行"账实比对"交叉审查，拒绝伪造映射，没有 `[SA_APPROVED]` 物理签章严禁代码合入基线。
*   **数据完整性 (GitOps Integrity)**：废弃低效的本地哈希侧车，拥抱基于内存态哈希校验与 Git 原生状态监控的轻量级防篡改机制。

---

## 🔄 核心协作协议 (SOP v3.9.0)

1.  **需求锚点化**: PRD 必须为每个功能分配唯一 ID (`[REQ_xxx]`)。
2.  **追溯索引单**: 开发者 (Coder) 写完纯净代码后，必须单独产出 JSON 结构的 Manifest 索引单 (`traceability_manifest.json`) 交差。
3.  **物理防漏扫描**: 项目经理 (PM) 仅对 Manifest 执行差集计算 (`PRD_IDs - Manifest_IDs`)，拦截漏项。
4.  **防骗门禁**: 架构师 (SA) 必须查验 Manifest 中的代码是否真实存在，防范 AI 伪造发票。
5.  **专家解锁**: 没有人类专家的审批指令，严禁进入下一研发阶段。
6.  **agentId 强制绑定**: PM 调用 `sessions_spawn` 唤醒子代理时，必须显式传入 `agentId`（`analyst-agent` / `architect-agent` / `devops-agent`），禁止省略，否则任务将派发到错误对象。
7.  **模板强制读取**: PM 唤醒 BA/SA 时，必须在任务指令中硬注入模板读取要求，子代理必须先 `read` 对应角色模板再开始产出，违者 PM 一票否决。
8.  **绝对路径协议**: 所有子代理任务指令中的文件路径必须使用绝对路径，严禁相对路径。

---

## 🛠️ SOP 标准工作流程 (Standard Workflow)
这是一套基于 **"智能感知、隐形门禁、原子交付"** 的工业级研发流程，支持新项目 (Standard) 与老项目 (Incremental) 双模驱动。

### 1. 物理立项与摸排 (Initiation & Discovery)
   - **指令**：`openclaw pm init --repo [项目名]`
   - **增量防御 (Incremental)**：如果是老项目，PM 强制指派 **架构师 (SA)** 产出 `legacy_code_anatomy.md` 摸排报告。

### 2. 需求锚点化阶段 (Requirement)
   - **执行**：指派 **分析师 (BA)** 编写带 `[REQ_xxx]` ID 的 PRD 至 `.staging/specs/`。
   - **专家确认**：人类专家执行审批，解锁架构设计权限。

### 3. 系统架构设计阶段 (Design)
   - **执行**：指派 **架构师 (SA)** 产出设计方案至 `.staging/design/`。
   - **专家确认**：人类专家执行审批，解锁代码编写权限。

### 4. 纯净编码与解耦追溯阶段 (Dev & Traceability)
   - **执行**：**开发 (Dev)** 编写纯净代码至 `.staging/src/`。**严禁在代码中写需求 ID 注释**。
   - **收据生成**：开发必须产出 `traceability_manifest.json`，显式声明需求映射。
   - **自动化扫描**：PM 拦截机比对 PRD 与 Manifest，漏项直接打回。

### 5. 防幻觉审查与测试阶段 (Peer Review & QA)
   - **交叉审查**：指派 **架构师 (SA)** 核查 Manifest 与真实源码，通过后在报告末尾敲上 `[SA_APPROVED]`。
   - **质量验证**：指派 **测试 (QA)** 在人类专家评审通过并下达验证指令后，于沙盒中执行用例，产出测试报告。

### 6. 原子化全家桶晋升阶段 (Atomic Promotion)
   - **指令**：PM 内部执行 `promote_release` 动作。
   - **底层拦截**：若缺失 `[SA_APPROVED]` 物理戳，或代码变动但 Manifest 未同步，晋升锁将物理阻断合并。
   - **业务逻辑**：将"需求+设计+源码+测试+报告+Manifest"一键从 `.staging/` 晋升至基线目录并同步云端。

---

## 🚀 实战智能体编排指南 (Actionable SOP)

> **流转机制说明**：在 VRT 实际处理流程中，每个阶段的产出件经用户确认后即自动流转到下一阶段——PM 完成原始需求澄清后，用户确认即流转到分析师 (BA)；BA 的产出件经用户评审确认即流转到设计师 (SA)，以此类推，直至最终原子化交付。

### 场景 A：从零启动的新项目开发
适用于从空仓库开始构建全新系统的场景。

1.  **立项初始化**
    *   **指令**: "老K，初始化新项目 [项目名]"
    *   **业务逻辑**: 系统将自动创建物理目录、初始化 Git 仓库并配置暂存区。默认采用"标准研发模式"，执行最严格的全链路锚点审计。PM 唤醒子代理时必须显式传入 `agentId` 并使用绝对路径。

2.  **需求定义**
    *   **指令**: "编写 [具体功能] 的 PRD 需求文档。"
    *   **系统动作**: BA 代理先读取 PRD 模板，再产出文档至暂存区。PM 自动执行哈希校验并通报。

3.  **方案设计**
    *   **指令**: "根据 PRD 进行系统方案设计。"
    *   **系统动作**: SA 代理先读取设计模板，再读取 PRD，产出包含 API、序列图和 DDL 的全量设计方案 `[FEATURE]_design.md`，以及设计级防漏索引单 `design_manifest.md` 至暂存区。

4.  **编码实现**
    *   **指令**: "根据设计方案完成核心逻辑实现。"
    *   **系统动作**: Dev 代理编写源码。系统强制将全量文件写入暂存区，并同步产出代码级物理索引单 `traceability_manifest.json`，严禁直接跳过评审入库。

5.  **质量网关 (CR & QA)**
    *   **指令**: "对暂存区代码进行 CR 评审；待专家确认后，对代码执行自动化测试。"
    *   **系统动作**: SA 核查 Manifest 与真实源码并输出 `cr_report.md`（必须含 `[SA_APPROVED]` 或 `[SA_REJECTED]` 签章）。人类专家确认 CR 通过后，QA 执行自动化测试并产出 `qa_report.md`。只有两者均为 **PASS** 时，代码才具备入库资格。

6.  **原子化部署**
    *   **指令**: "老K，执行原子化部署，推送到代码仓。"
    *   **系统动作**: 校验"指纹+评审+测试"凭证，一键将全量交付包分发至 `src/`、`docs/` 及 `tests/` 目录并提交 Git。

---

### 场景 B：既有项目的接管与增量开发
> 适用于在已有代码（如 GitCode/GitHub 既有项目）基础上进行功能迭代的场景。强调 **"强制巡查 -> 差量索引 -> 原子交付"**。

1.  **物理接管与模式锁定 (Takeover & Lock)**
    *   **指令**: "老K，接管现有项目 [仓库 URL]"
    *   **业务逻辑**: PM 探测到目录内存在 `.git` 目录或业务资产（如 `src/`、`package.json` 等），**自动**将项目模式锁定为 `incremental`。此时起，若无解剖报告，后续需求将被物理驳回。

2.  **强制巡查先行 (Discovery First)**
    *   **指令**: "扫描旧代码结构。"
    *   **系统动作**: SA 产出 `legacy_code_anatomy.md` 至暂存区。PM 批准后，报告晋升至基线并**自动触发 Git Push** 作为合规证据。

3.  **增量需求锚点化 (Anchored Requirement)**
    *   **指令**: "编写 [新功能] 的增量 PRD。"
    *   **系统动作**: BA 自动读取解剖报告，产出带 `[REQ_NEW_xxx]` ID 的规范文档。

4.  **差量架构与索引 (Manifest Design)**
    *   **指令**: "产出增量设计方案。"
    *   **系统动作**: SA 先读取设计模板，再自动生成增量方案 `[FEATURE]_design.md` 和设计级防漏索引单 `design_manifest.md`，建立新需求与架构模块的逻辑映射。PM 隐形比对索引覆盖率。

5.  **受控代码迭代 (Controlled Coding)**
    *   **指令**: "完成代码修改。"
    *   **系统动作**: Dev 的修改文件暂存于 `.staging/`，并同步生成代码级物理索引单 `traceability_manifest.json`。修改必须符合架构设计的意图，严禁直接污染本地源码。

6.  **全量回归验证 (QA)**
    *   **指令**: "对新功能进行验证，并运行现有测试套件执行全量回归。"
    *   **系统动作**: 物理验证新代码未导致旧功能失效，产出 `qa_report.md`。

7.  **原子化全家桶交付 (GitOps Delivery)**
    *   **指令**: "老K，执行原子化部署。"
    *   **系统动作**: 系统执行文件覆盖替换 -> **自动打包 Commit** -> **自动 Push 到远程仓库**。实现 Click-to-Cloud。

---

## 📂 核心存储架构
*   **项目根目录**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/`
*   **基线资产 (Baseline)**: `docs/specs/`, `docs/design/`, `docs/reviews/`, `src/`, `tests/`
*   **受控中心 (Staging)**: `.staging/` (工作流状态机 `workflow_state.json` 与追溯桥接 `traceability_manifest.json`)

---

## 📊 可视化监控面板 (OpenClaw Agent Dashboard)

为 VRT 提供配套的 Web 可视化监控能力，实时展示多 Agent 协作状态、会话日志、工具调用链路等关键运行指标。

- **项目地址**: [openclaw-agent-dashboard](https://github.com/Umarchen/openclaw-agent-dashboard)
- **安装方式**: 在 OpenClaw 环境中执行以下命令即可一键安装：

```bash
openclaw plugins install openclaw-agent-dashboard@latest
```

安装完成后，Dashboard 将随 Gateway 自动启动，通过本地浏览器访问控制面板即可监控整个虚拟研发团队的实时运行状态。

---
**由 OpenClaw & 老K 经理 (SOP v3.9.0 Smart-Core) 为您保驾护航**
