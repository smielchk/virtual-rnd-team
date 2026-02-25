# Virtual R&D Team - User Manual (用户指南 v3.2+)

## 1. 简介

欢迎使用 **Virtual R&D Team (虚拟研发团队)**。这是一套基于 OpenClaw 平台、遵循 **SOP v3.2+** 规范的端到端智能软件开发方案。

本系统的核心逻辑是：**文档驱动设计，物理核验交付**。

---

## 2. 团队编制与核心原则

### 2.1 角色分工
*   **项目经理 (老K)**: 您对话的唯一窗口。负责调度、核验产出、风险预警。
*   **分析师 (Analyst)**: 负责 PRD 编写。
*   **架构师 (Architect)**: 负责 API 规格、DDL 设计、代码评审。
*   **开发与测试**: 负责工程落地与质量闭环。

### 2.2 核心协作协议 (SOP v3.2+)
*   **物理核验**: 所有任务完成后，老K 会强制执行 `ls` 或 `read` 核验文件。
*   **API 韧性**: 系统内置 `healer` 机制，自动处理 `429` 等 API 频率限制，确保任务不因模型波动而静默失败。

---

## 3. 快速上手实战

### Step 1: 项目立项 (Initiation)
**User**: "老K，初始化一个新项目 `open-crm-v2`。"
> **老K 动作**: 创建 `projects/open-crm-v2/` 目录树及 `MASTER_PRD.md`。

### Step 2: 需求确认 (PRD Stage)
**User**: "我想做一个支持 JWT 和 RBAC 的系统。"
> **产出核验**: 老K 唤醒 Analyst 并在任务结束时反馈：`[Verified] 需求规格书已入库至 docs/requirements/`。

### Step 3: 架构输出 (Design Stage)
**User**: "开始设计数据库和 API。"
> **产出核验**: 老K 调度 Architect 输出 DDL 和 OpenAPI 规范。您可以要求老K：“老K，检查一下 DDL 文件是否存在”。

---

## 4. 异常处理与自愈 (Resilience)

### 4.1 API 频率限制 (429 Error)
当底层模型达到调用限额时，系统会：
1.  自动切换至轻量级模型（如 Flash）。
2.  由 `healer.py` 捕获异常并尝试断点重连。
3.  如果重试失败，老K 会显式向您报告 **“任务阻塞”**，绝不进行虚假汇报。

### 4.2 交付物核验失败
如果子代理声称完成但老K 物理核验未找到文件，老K 会自动判定任务为 **“FAILED”** 并重新下发，或向您申请人工干预。

---

## 5. 存储规范 (Storage)

*   **活跃项目**: `projects/<project_name>/`
*   **已关停项目**: `archive/projects/<project_name>/`
*   **技能配置**: `skills/<agent_role>/.env`

---
**由 OpenClaw & 老K 经理 (SOP v3.2+) 为您保驾护航**
