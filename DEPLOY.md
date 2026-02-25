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
必须修改您的 `openclaw.json` (或通过 `openclaw gateway config` 补丁) 以允许 Agent 间协作。

### 3.1 Agent 准入 (Allowlist)
在 `agents` 配置块中，确保以下 ID 被激活并授权：
```json
{
  "agents": {
    "allow": [
      "project-manager",
      "analyst-agent",
      "architect-agent",
      "devops-agent"
    ]
  }
}
```

### 3.2 权限授予 (Capabilities)
*   **project-manager**: 需要 `sessions:spawn`, `sessions:history`, `exec`, `files` 权限以进行任务调度与物理核验。
*   **devops-agent / architect-agent**: 需要 `files`, `exec` 权限以进行代码编写与 DDL 执行。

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
