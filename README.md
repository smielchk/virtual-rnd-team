# 🏗️ OpenClaw 虚拟研发团队 (Virtual R&D Team)

这是一个基于 OpenClaw 平台、由多 Agent 协同工作的端到端智能软件开发方案。遵循 **SOP v3.2+** 规范，通过**文档驱动**与**物理核验**，实现从“需求想法”到“高质量代码入库”的全自动流转。

## 🌟 核心价值
*   **物理核验 (Old K Rule)**：PM 强制执行产出物路径核验，杜绝 Agent 静默失败。
*   **API 韧性 (Healer)**：内置自愈机制，自动处理模型配额限速 (429 Error)。
*   **产研一体化**：项目资产存储于 `projects/` 目录，实现管理与产出的深度绑定。

---

## 🔄 核心协作协议 (SOP v3.2+)

1.  **显性化交付**: 所有产出必须以物理文件形式存储在 `projects/` 下。
2.  **双重核验**: 子代理汇报后，主代理 (老K) 必须物理核验文件存在且合规。
3.  **模型降级**: 遇 API 繁忙自动切换备用模型，保障链路不中断。

---

## 🚀 快速上手指南

### 1. 环境准备
参考 [DEPLOY.md](./DEPLOY.md)。确保 `skills/` 已挂载，`.env` 已配置 Token。

### 2. 开始你的第一个项目 (实战 NLI 指令)

#### Step 1: 规范化立项
> **User**: "老K，初始化一个新项目 `my-crm-app`，描述为企业级 CRM。"
*   **老K 动作**: 在 `projects/my-crm-app/` 下生成骨架及 `MASTER_PRD.md`。

#### Step 2: 需求下发与评审
> **User**: "我想做一个支持 JWT 和 RBAC 的鉴权模块，安排分析师出 PRD。"
*   **反馈**: 老K 唤醒 Analyst 产出文档，并反馈：`[Verified] 需求规格书已存放至 docs/requirements/`。
*   **评审**: 用户回复 **“评审通过”**，锁定需求 Baseline。

#### Step 3: 架构设计与核验
> **User**: "根据 PRD 开始架构设计，输出 DDL 和 API 规格。"
*   **反馈**: 老K 调度 Architect。任务结束后，老K 自动执行 `ls` 核验文件。

#### Step 4: 开发、CR 与 QA 闭环
> **User**: "设计已过，开始编码实现并完成测试。"
*   **老K 动作**: 
    1. 指挥 **Coder** 实现功能。
    2. 唤醒 **Architect** 进行 Code Review (CR)。
    3. 指挥 **Tester** 运行自动化测试并输出报告。

---

## 📂 存储规范
*   **项目资产**: `projects/` (本地存储，受 `.gitignore` 保护，不上传 GitHub)。
*   **团队框架**: `skills/`, `docs/`, `README.md` (同步至 GitHub)。
*   **归档区**: `archive/` (已关停项目的历史遗迹)。

---
**由 OpenClaw & 老K 经理 (SOP v3.2+) 为您保驾护航**
