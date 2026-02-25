# Virtual R&D Team - Deployment Guide (部署指南)

## 1. 基础环境
*   **OpenClaw**: v1.4.0+ (需支持 `sessions_spawn`)
*   **OS**: Linux / macOS
*   **Tools**: `git`, `python 3.11+`, `gh` CLI (可选)

---

## 2. 技能挂载 (Skills Setup)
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

要实现多 Agent 协同，必须在 `openclaw.json` 中配置正确的 Agent 列表及其协作关系。以下是当前环境的基准配置参考：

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

### 3.2 关键要点说明
1.  **`allowAgents`**: 在主代理 (`main`) 的配置下，必须显式列出允许派生（spawn）的子代理 ID。
2.  **`agentToAgent`**: 必须设置为 `true`，以允许不同 Agent 之间的通信。
3.  **模型别名**: 推荐在 `defaults.models` 中配置 `gemini` 和 `gemini-flash` 别名，以便触发 `healer` 机制时的自动模型降级。

---

## 4. 密钥管理 (.env)
在每个 Agent 目录下的 `.env` 文件中配置相应的 API KEY 和 Git Token。
*   **必填**: `LLM_API_KEY` (建议配置多个别名以防 429)。

---

## 5. 验证部署
在 OpenClaw 中输入：
> "老K，显示当前虚拟团队状态。"

如果老K 能正确列出上述四个 Agent 且不报错，则部署成功。

---
**由 OpenClaw & 老K 经理为您保驾护航**
