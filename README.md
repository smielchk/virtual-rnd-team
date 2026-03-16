# 🏗️ OpenClaw 虚拟研发团队 (Virtual R&D Team)

这是一个基于 OpenClaw 平台、由多 Agent 协同工作的端到端智能软件开发方案。遵循 **v3.8.0 Smart-Core (Decoupled Traceability)** 架构，通过**解耦式需求追溯**、**防幻觉审查锁**以及**人类专家硬门禁**，实现高可靠、工业级的自动化研发。

## 🌟 核心价值
*   **物理隔离 (Strict Staging)**：所有产出先入 `.staging` 暂存区，通过原子晋升锁拦截污染，保障基线绝对纯净。
*   **解耦追溯 (Decoupled Traceability)**：废除侵入式的源码内联注释。通过独立的 `traceability_manifest.md` 物理桥接需求与代码，100% 释放 AI 编码算力。
*   **防幻觉审查 (Anti-Hallucination Lock)**：架构师 (SA) 强制执行“账实比对”交叉审查，拒绝伪造映射，没有 `[SA_APPROVED]` 物理签章严禁代码合入基线。
*   **数据完整性 (GitOps Integrity)**：废弃低效的本地哈希侧车，拥抱基于内存态哈希校验与 Git 原生状态监控的轻量级防篡改机制。

---

## 🔄 核心协作协议 (SOP v3.8.0)

1.  **需求锚点化**: PRD 必须为每个功能分配唯一 ID (`[REQ_xxx]`)。
2.  **追溯索引单**: 开发者 (Coder) 写完纯净代码后，必须单独产出 Manifest 索引单交差。
3.  **物理防漏扫描**: 项目经理 (PM) 仅对 Manifest 执行差集计算 (`PRD_IDs - Manifest_IDs`)，拦截漏项。
4.  **防骗门禁**: 架构师 (SA) 必须查验 Manifest 中的代码是否真实存在，防范 AI 伪造发票。
5.  **专家解锁**: 没有人类专家的审批指令，严禁进入下一研发阶段。

---

## 🛠️ SOP 标准工作流程 (Standard Workflow)
这是一套基于 **“智能感知、隐形门禁、原子交付”** 的工业级研发流程，支持新项目 (Standard) 与老项目 (Incremental) 双模驱动。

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
   - **收据生成**：开发必须产出 `traceability_manifest.md`，显式声明需求映射。
   - **自动化扫描**：PM 拦截机比对 PRD 与 Manifest，漏项直接打回。

### 5. 防幻觉审查与测试阶段 (Peer Review & QA)
   - **交叉审查**：指派 **架构师 (SA)** 核查 Manifest 与真实源码，通过后在报告末尾敲上 `[SA_APPROVED]`。
   - **质量验证**：指派 **测试 (QA)** 在沙盒中执行用例，产出测试报告。

### 6. 原子化全家桶晋升阶段 (Atomic Promotion)
   - **指令**：PM 内部执行 `promote_release` 动作。
   - **底层拦截**：若缺失 `[SA_APPROVED]` 物理戳，或代码变动但 Manifest 未同步，晋升锁将物理阻断合并。
   - **业务逻辑**：将“需求+设计+源码+测试+报告+Manifest”一键从 `.staging/` 晋升至基线目录并同步云端。

---

## 🚀 实战智能体编排指南

本指令集经过 **v3.8.0 Smart-Core** 架构验证，PM 通过 `sessions_spawn` (指定 `agentId`) 调度全员。

*   **指派 BA 写需求**： 
    > "老K，让分析师编写 `my-crm` 的登录模块 PRD。"
*   **指派 SA 做设计/摸排**： 
    > "让架构师根据 PRD 产出技术设计方案。" / "让架构师先对旧代码进行解剖摸排。"
*   **指派 Coder 写代码**： 
    > "让开发根据方案完成代码编写，并记得产出 Manifest 映射单。"
*   **触发 SA 交叉审查 (CR)**： 
    > "代码写完了，老K，让架构师去做 Code Review，核实映射是不是真的，记得盖章。"
*   **专家审批解锁**： 
    > "老K，确认需求/设计无误，**批准 (Approve)** 进入下一阶段。"
*   **执行原子晋升**： 
    > "老K，验收通过，执行原子化晋升入库。"

---

## 📂 核心存储架构
*   **项目根目录**: `${VRT_WORKSPACE_ROOT}/projects/${PROJECT_NAME}/`
*   **基线资产 (Baseline)**: `docs/specs/`, `docs/design/`, `docs/reviews/`, `src/`, `tests/`
*   **受控中心 (Staging)**: `.staging/` (工作流状态机 `workflow_state.json` 与追溯桥接 `traceability_manifest.md`)

---
**由 OpenClaw & 老K 经理 (SOP v3.8.0 Smart-Core) 为您保驾护航**
