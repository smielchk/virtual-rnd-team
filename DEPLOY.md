# Virtual R&D Team - Deployment Guide (部署指南)

## 1. 基础环境
*   **OpenClaw**: v1.4.0+ (需支持 `sessions_spawn`)
*   **OS**: Linux / macOS (推荐 Linux，以支持 `fcntl` 文件锁)
*   **Tools**:
    *   `git`: 核心版本控制
    *   `python 3.11+`: 驱动工作流脚本
    *   `gh` CLI: **必须安装**。用于自动化创建 GitHub 仓库、管理 Labels 及 PR（安装指引见下文）。

---

## 2. 核心工具安装指引

### 2.1 安装 GitHub CLI (`gh`)
系统深度依赖 `gh` 执行跨仓库自动化操作，请确保其已正确安装并认证。

**Linux (Debian/Ubuntu):**
```bash
type -p curl >/dev/null || (sudo apt update && sudo apt install curl -y)
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
sudo chmod go+r /usr/share/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
sudo apt update
sudo apt install gh -y
```

**macOS:**
```bash
brew install gh
```

**认证登录:**
```bash
gh auth login
# 按照提示选择 github.com -> HTTPS -> Login with a web browser 进行授权
```

---

## 3. 技能挂载 (Skills Setup)
将本项目 `skills/` 下的 Agent 目录挂载到 OpenClaw 的工作区。
建议使用软链接：
```bash
ln -s /path/to/virtual-rnd-team/skills/analyst-agent ~/.openclaw/workspace/skills/
ln -s /path/to/virtual-rnd-team/skills/architect-agent ~/.openclaw/workspace/skills/
ln -s /path/to/virtual-rnd-team/skills/devops-agent ~/.openclaw/workspace/skills/
ln -s /path/to/virtual-rnd-team/skills/project-manager ~/.openclaw/workspace/skills/
```

---

## 3. OpenClaw 平台配置 (Critical!)

要实现多 Agent 协同，必须在 `openclaw.json` 中配置正确的 Agent 列表及其协作关系。

### 3.1 核心配置结构 (`openclaw.json`)
```json
{
  "agents": {
    "defaults": {
      "model": { "primary": "google/gemini-3-pro-preview" },
      "subagents": { "maxConcurrent": 8 }
    },
    "list": [
      {
        "id": "main",
        "name": "Project Manager (Old K)",
        "subagents": {
          "allowAgents": [
            "analyst-agent",
            "architect-agent",
            "devops-agent"
          ]
        }
      },
      { "id": "analyst-agent", "name": "Analyst Agent" },
      { "id": "architect-agent", "name": "Architect Agent" },
      { "id": "devops-agent", "name": "DevOps Agent (Dev & QA)" }
    ]
  },
  "tools": {
    "agentToAgent": { "enabled": true }
  }
}
```

---

## 4. 密钥管理与环境变量 (.env)

为了确保系统端到端的连通性，必须在 `project-manager/` 技能目录下创建或更新 `.env` 文件。该文件包含了驱动整个虚拟研发流水线的核心凭证。

### 4.1 必填项清单 (Configuration Required)

| 变量名 | 说明 | 示例值 |
| :--- | :--- | :--- |
| `VRT_WORKSPACE_ROOT` | **核心工作区路径**。定义虚拟研发团队存放项目的物理根目录，实现路径解耦。 | `/path/to/virtual-rnd-team` |
| `LLM_API_KEY` | **推理算力密钥**。用于 BA/SA/Dev/QA 各代理调用大模型进行逻辑推理。 | `AIzaSy...` |
| `GITCODE_TOKEN` | **远程仓库凭证**。用于自动初始化 GitCode 代码仓、管理 Issues 和推送代码。 | `sRW3-hft...` |
| `GITHUB_TOKEN` | **GitHub 凭证** (可选)。若使用 GitHub 作为代码托管平台则必填。 | `ghp_...` |
| `JWT_SECRET` | **业务开发密钥**。用于测试验证环节（如认证模块）的加密签名。 | `super-secret-key` |

### 4.2 配置示例
在 `skills/project-manager/.env` 中写入：
```bash
# 路径配置
VRT_WORKSPACE_ROOT=/home/rancle/.openclaw/workspace/virtual-rnd-team

# 算力与代码仓库
LLM_API_KEY=AIzaSy...
GITCODE_TOKEN=sRW3-hft...
GITHUB_TOKEN=

# 业务开发相关
JWT_SECRET=your_random_secret_string
```

---

## 5. 验证部署
在 OpenClaw 中输入：
> "老K，显示当前虚拟团队状态。"

如果老K 能正确列出上述四个 Agent 且不报错，且物理路径核验正常，则部署成功。

---
**版本**: 3.7.1 (环境变量硬化版)
**维护**: 老K经理 (Manager Old K)
