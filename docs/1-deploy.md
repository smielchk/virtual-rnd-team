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

### 2.1 安装 Git 核心工具 (`git`)
VRT 的状态机流转与物理部署深度依赖 Git 的本地管理能力。

**Debian/Ubuntu:**
```bash
sudo apt update && sudo apt install git -y
```

**Windows:**
```powershell
winget install --id Git.Git -e --source winget
```

### 2.2 安装 GitHub CLI (`gh`)
系统深度依赖 `gh` 执行自动化操作，请确保其已正确安装并认证。

**Debian/Ubuntu:**
```bash
type -p curl >/dev/null || (sudo apt update && sudo apt install curl -y)
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
sudo chmod go+r /usr/share/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
sudo apt update && sudo apt install gh -y
```

**Windows:**
```powershell
winget install --id GitHub.cli
```

**认证登录 (所有系统通用):**
```bash
gh auth login
```

### 2.3 安装 Python 依赖库
虚拟团队的管理脚本需要以下三方库：
```bash
pip install requests python-dotenv
```

### 2.4 [可选/暂未使用] 安装 AI-IDE 工具 (`opencode`)
> **[老K 批注 - 2026-03-24]**: 经段博确认，当前 VRT 架构方案暂未使用 `opencode` 进行代码重构。DevOps 代理依托原生工具链与 `traceability_manifest.json` 机制运转。此步骤暂行挂起。
```bash
# npm i -g opencode-ai (当前方案不依赖此工具)
```

---

## 3. 技能挂载 (Skills Setup)
在 `openclaw.json` 中配置 `skills` 字段，直接加载本项目内的技能目录：
```json
"skills": {
  "load": {
    "extraDirs": ["XXX/virtual-rnd-team/skills"],
    "watch": true
  }
}
```
*(注意：请将 `XXX` 替换为实际的系统绝对路径)*

---

## 4. OpenClaw 平台配置 (openclaw.json)

要实现多 Agent 协同，必须在 `openclaw.json` 中配置正确的 Agent 列表及其协作关系。

> **[兼容说明]**: `agents.defaults.llm.idleTimeoutSeconds: 0` 仅适用于 **OpenClaw 2026.3.31 及以上** 版本。若使用更低版本，请移除该字段，否则可能导致配置解析错误。

### 4.1 核心配置结构
```json
{
  "agents": {
    "defaults": {
      "model": { "primary": "google/gemini-3-pro-preview" },
      "llm": { "idleTimeoutSeconds": 0 },
      "subagents": { "maxConcurrent": 8 }
    },
    "list": [
      {
        "id": "Project-Manager",
        "default": true,
        "name": "Project Manager (Old K)",
        "skills": ["project-manager"],
        "subagents": {
          "allowAgents": ["analyst-agent", "architect-agent", "devops-agent"]
        }
      },
      { 
        "id": "analyst-agent", 
        "name": "Analyst Agent",
        "skills": ["analyst-agent"],
        "tools": { "fs": { "workspaceOnly": false } }
      },
      { 
        "id": "architect-agent", 
        "name": "Architect Agent",
        "skills": ["architect-agent"],
        "tools": { "fs": { "workspaceOnly": false } }
      },
      { 
        "id": "devops-agent", 
        "name": "DevOps Agent (Dev & QA)",
        "skills": ["devops-agent"],
        "tools": { "fs": { "workspaceOnly": false } }
      }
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
| `GITCODE_TOKEN` | **是** | GitCode 远程仓库凭证 (Personal Access Token)。 |
| `GITHUB_TOKEN` | **是** | GitHub 凭证（使用 GitHub 时必填）。 |
| `VRT_SC_PROVIDER` | 是 | 托管商 (gitcode 或 github，默认 github)。 |
| `VRT_SC_NAMESPACE` | 是 | 仓库命名空间 (GitCode 组或用户名)。 |

---

## 6. 验证部署
在 OpenClaw 中输入：
> "老K，显示当前虚拟团队状态。"

如果老K 能正确列出上述四个 Agent 且不报错，且物理路径核验正常，则部署成功。

---

## 7. 📊 可视化监控面板 (OpenClaw Agent Dashboard)

为 VRT 提供配套的 Web 可视化监控能力，实时展示多 Agent 协作状态、会话日志、工具调用链路等关键运行指标。

- **项目地址**: [openclaw-agent-dashboard](https://github.com/Umarchen/openclaw-agent-dashboard)
- **安装方式**: 在 OpenClaw 环境中执行以下命令即可一键安装：

```bash
openclaw plugins install openclaw-agent-dashboard@latest
```

安装完成后，Dashboard 将随 Gateway 自动启动，通过本地浏览器访问控制面板即可监控整个虚拟研发团队的实时运行状态。

---
**版本**: 3.8.0 (Smart-Core)
**签发人**: 老K经理 (Manager Old K)
