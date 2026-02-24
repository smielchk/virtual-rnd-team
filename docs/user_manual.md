# Virtual R&D Team - User Manual (用户指南)

## 1. 简介

欢迎使用 **Virtual R&D Team (虚拟研发团队)**。这是一套让您通过自然语言对话，指挥一整支“数字软件团队”完成从想法到交付全过程的解决方案。

您只需要负责“出主意”和“验收结果”，剩下的琐碎工作交给 Agent 团队。

---

## 2. 团队编制与分工

| 角色 | 昵称 | 您在什么时候找他？ |
| :--- | :--- | :--- |
| **项目经理** | **老K** | 您对话的唯一窗口。立项、查看进度、汇报风险。 |
| **需求分析师** | **Analyst** | 细化需求，写 PRD，把模糊的想法变清。 |
| **系统架构师** | **Architect** | 画时序图、设计数据库、检查开发代码写的对不对。 |
| **开发工程师** | **Coder** | 撸代码、修 Bug、保证代码安全。 |
| **测试工程师** | **Tester** | 跑测试用例、找茬、保障质量。 |

---

## 3. 快速上手 (NLI 场景实战)

### Step 1: 项目点火 (Initiation)
**User**: "老K，初始化一个新项目 `open-crm-v1`，描述为企业级开源CRM。"
> **老K 的动作**: 创建 GitCode/GitHub 仓库，初始化标签。

### Step 2: 需求脑暴 (Analysis)
**User**: "我想做一个支持 JWT 鉴权和 RBAC 权限的客户管理系统。"
> **老K 的动作**: 唤醒 Analyst。
> **产出**: `docs/specs/auth_spec.md`。

### Step 3: 蓝图绘制 (Design)
**User**: "需求没问题，开始设计吧。"
> **老K 的动作**: 唤醒 Architect。
> **产出**: `docs/design/auth_design.md`（含时序图和建表 SQL）。

### Step 4: 自动化交付 (Coding & Testing)
**User**: "开始开发并测通它。"
> **老K 的动作**:
> 1.  指挥 **Coder** 写代码。
> 2.  指挥 **Architect** 评审代码（不合格自动打回）。
> 3.  指挥 **Tester** 执行自动化测试。
> 4.  **交付**: 代码推送至您的远程仓库。

---

## 4. 关键配置项

### 4.1 环境变量 (.env)
在 `skills/project-manager/.env` 中配置您的动力源：
*   `GITCODE_TOKEN`: 连接 GitCode。
*   `GITHUB_TOKEN`: 连接 GitHub。
*   `LLM_API_KEY`: 提供思考能力（支持中文输出）。

### 4.2 团队名册 (team.json)
您可以修改 `data/team.json` 来调整您的 ID（GitHub Handle），确保任务指派正确。

---

## 5. 常见异常处理

*   **“评审未通过 (Review FAIL)”**: 这是正常现象。老K 会自动让开发重修。通常是因为代码没按设计图写。
*   **“三振出局”**: 如果同一个功能失败 3 次，老K 会弹窗求助，请您亲自看一眼 `docs/reviews/` 下的报告。
*   **“404 错误”**: 检查 `.env` 里的 Token 是否有权限，或者仓库名是否写错。

---
**由 OpenClaw & 老K 经理为您保驾护航**
