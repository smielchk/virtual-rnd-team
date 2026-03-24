# Virtual R&D Team - Deployment Guide (部署指南)

## 1. 基础环境
*   **OpenClaw**: v1.4.0+ (需支持 `sessions_spawn`)
*   **OS**: Linux / macOS (推荐 Linux，以支持 `fcntl` 文件锁)
*   **Tools**:
    *   `git`: 核心版本控制
    *   `python 3.11+`: 驱动工作流脚本
    *   `node.js`: 运行 OpenClaw 及 AI-IDE 工具

---

## 2. 核心工具安装与环境补全

### 2.1 安装 GitHub CLI (`gh`)
系统深度依赖 `gh` 执行自动化操作，请确保其已正确安装并认证。

**Debian/Ubuntu:**
```bash
type -p curl >/dev/null || (sudo apt update && sudo apt install curl -y)
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
sudo chmod go+r /usr/share/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
sudo apt update && sudo apt install gh -y
```

**认证登录:**
```bash
gh auth login
```

### 2.2 安装 Python 依赖库
虚拟团队的管理脚本需要以下三方库：
```bash
pip install requests python-dotenv
```

### 2.3 安装 AI-IDE 工具 (`opencode`)
用于 DevOps 代理进行高精度的代码重构与维护：
```bash
npm i -g opencode-ai
```

---

## 3. 技能挂载 (Skills Setup)
建议使用软链接将本项目 `skills/` 下的目录挂载到 OpenClaw 工作区：
```bash
# 示例：假设本项目位于 ~/vrt
ln -s ~/vrt/skills/analyst-agent ~/.openclaw/workspace/skills/
ln -s ~/vrt/skills/architect-agent ~/.openclaw/workspace/skills/
ln -s ~/vrt/skills/devops-agent ~/.openclaw/workspace/skills/
ln -s ~/vrt/skills/project-manager ~/.openclaw/workspace/skills/
```

---

## 4. OpenClaw 平台配置 (openclaw.json)

要实现多 Agent 协同，必须在 `openclaw.json` 中配置正确的 Agent 列表及其协作关系。

### 4.1 核心配置结构
```json
{
  "agents": {
    "defaults": {
      "model": { "primary": "google/gemini-3-pro-preview" },
      "subagents": { "maxConcurrent": 8 }
    },
    "list": [
      {
        "id": "Project-Manager",
        "default": true,
        "name": "Project Manager (Old K)",
        "subagents": {
          "allowAgents": ["analyst-agent", "architect-agent", "devops-agent"]
        }
      },
      { "id": "analyst-agent", "name": "Analyst Agent" },
      { "id": "architect-agent", "name": "Architect Agent" },
      { "id": "devops-agent", "name": "DevOps Agent (Dev & QA)" }
    ]
  },
  "tools": {
    "agentToAgent": { "enabled": true, "allow": ["Project-Manager", "analyst-agent", "architect-agent", "devops-agent"] }
  }
}
```

---

## 5. 密钥管理与环境变量 (.env)

在 `project-manager/` 技能目录下创建 `.env` 文件：

| 变量名 | 必须 | 说明 |
| :--- | :--- | :--- |
| `VRT_WORKSPACE_ROOT` | **是** | **核心基准路径**。定义存放项目的物理根目录。 |
| `LLM_API_KEY` | **是** | 推理算力密钥 (Google Gemini)。 |
| `GITCODE_TOKEN` | **是** | GitCode 远程仓库凭证 (Personal Access Token)。 |
| `GITHUB_TOKEN` | 否 | GitHub 凭证（使用 GitHub 时必填）。 |
| `VRT_SC_PROVIDER` | 是 | 托管商 (gitcode 或 github，默认 github)。 |
| `VRT_SC_NAMESPACE` | 是 | 仓库命名空间 (GitCode 组或用户名)。 |
| `JWT_SECRET` | 否 | 业务开发密钥（用于认证模块测试）。 |

---

## 6. 验证部署
在 OpenClaw 中输入：
> "老K，显示当前虚拟团队状态。"

如果老K 能正确列出上述四个 Agent 且不报错，且物理路径核验正常，则部署成功。

---
**版本**: 3.7.2 (依赖完备版)
**签发人**: 老K经理 (Manager Old K)
