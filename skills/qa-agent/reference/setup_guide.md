# QA Agent 环境配置指南

> 本文档说明使用 QA Agent 所需的 OpenClaw 配置，供项目使用者参考。

---

## 1. OpenClaw Agent 注册

QA Agent 作为独立 Agent 运行，需在 OpenClaw 配置文件 `openclaw.json` 中注册。

### 1.1 在 `agents.list` 中注册

```jsonc
{
  "agents": {
    "list": [
      // ... 其他 Agent ...
      {
        "id": "qa-agent",
        "name": "QA Agent (Quality Assurance)"
      }
    ]
  }
}
```

### 1.2 PM 的 subagent 白名单

PM 通过 `sessions_spawn` 派发 QA Agent，需在 PM 的 `subagents.allowAgents` 中包含 `qa-agent`：

```jsonc
{
  "agents": {
    "list": [
      {
        "id": "Project-Manager",
        "default": true,
        "name": "Project Manager",
        "subagents": {
          "allowAgents": [
            "analyst-agent",
            "architect-agent",
            "devops-agent",
            "qa-agent"  // ← 必须包含
          ]
        }
      }
    ]
  }
}
```

### 1.3 Agent-to-Agent 通信白名单

QA Agent 需要与 PM 进行 sessions_send 通信（修复循环、汇报等），需在 `tools.agentToAgent.allow` 中包含：

```jsonc
{
  "tools": {
    "agentToAgent": {
      "enabled": true,
      "allow": [
        "Project-Manager",
        "analyst-agent",
        "architect-agent",
        "devops-agent",
        "qa-agent"  // ← 必须包含
      ]
    }
  }
}
```

---

## 2. Skill 文件部署

QA Agent 的 Skill 文件需放置在 OpenClaw workspace 的 skills 目录下：

```
${WORKSPACE}/skills/qa-agent/
├── SKILL.md                                    # 核心入口（OpenClaw 自动加载）
└── reference/                                  # 参考文档（按需加载）
    ├── checklist_template.md
    ├── qa_report_template.md
    ├── self_reflection_protocol.md
    ├── runtime_verification_guide.md
    ├── knowledge_compound_protocol.md
    ├── sandbox_guide.md
    ├── token_budget_strategy.md
    └── setup_guide.md                          # 本文件
```

OpenClaw 会自动扫描 `skills/` 目录，通过 SKILL.md 的 frontmatter `name: qa-agent` 识别并加载该 Agent。

---

## 3. 依赖工具

QA Agent 运行时可能需要以下工具（取决于审查级别和项目类型）：

| 工具 | 用途 | 必需 | 对应审查级别 |
|------|------|------|-------------|
| `exec` | 执行命令（代码扫描、测试运行） | ✅ | L/M/S |
| `read` | 读取文件（源码审查） | ✅ | L/M/S |
| `write` | 写入报告 | ✅ | L/M/S |
| `browser` | 浏览器截图/交互验证 | 运行时验证 | S（Python B/S） |
| `web_fetch` | HTTP 请求（API 验证） | 运行时验证 | S（Python B/S） |
| `uv` | Python 虚拟环境管理 | 运行时验证 | S（Python B/S） |

---

## 4. 配置验证

部署完成后，可通过以下方式验证配置是否正确：

### 4.1 检查 Agent 注册

```bash
# 检查 openclaw.json 中 qa-agent 是否注册
grep -A 2 '"qa-agent"' openclaw.json
```

### 4.2 检查 Skill 加载

在 OpenClaw 主会话中执行 `sessions_spawn` 测试：

```
PM → sessions_spawn agentId: "qa-agent" task: "测试连接"
```

如果成功返回结果，说明配置正确。

### 4.3 常见问题

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| `sessions_spawn` 报错 "agent not found" | `openclaw.json` 未注册 `qa-agent` | 添加到 `agents.list` |
| `sessions_spawn` 报错 "not allowed" | PM 的 `allowAgents` 未包含 `qa-agent` | 添加白名单 |
| QA Agent 无法读取 `.staging/` | workspace 路径配置错误 | 检查 `agents.defaults.workspace` |
| browser 工具不可用 | 浏览器未启动或配置缺失 | 参考 OpenClaw 文档配置 browser |

---

## 5. 最小配置示例

以下是一个完整的 `openclaw.json` 片段，展示 QA Agent 相关的最小配置：

```jsonc
{
  "agents": {
    "defaults": {
      "workspace": "/path/to/your/workspace",
      "subagents": {
        "maxConcurrent": 8
      }
    },
    "list": [
      {
        "id": "Project-Manager",
        "default": true,
        "subagents": {
          "allowAgents": ["analyst-agent", "architect-agent", "devops-agent", "qa-agent"]
        }
      },
      { "id": "analyst-agent", "name": "Analyst Agent" },
      { "id": "architect-agent", "name": "Architect Agent" },
      { "id": "devops-agent", "name": "DevOps Agent" },
      { "id": "qa-agent", "name": "QA Agent (Quality Assurance)" }
    ]
  },
  "tools": {
    "agentToAgent": {
      "enabled": true,
      "allow": ["Project-Manager", "analyst-agent", "architect-agent", "devops-agent", "qa-agent"]
    }
  }
}
```

---

## 6. 与其他 Agent 的协作关系

```
PM (Project-Manager)
 ├── spawn → analyst-agent    → PRD
 ├── spawn → architect-agent  → Design + Checklist + CR
 ├── spawn → devops-agent     → 编码实现
 └── spawn → qa-agent         → 质量审查 + 验收验证
                                  ├── 读取 .staging/src/ (Code Agent 产出)
                                  ├── 读取 .staging/reviews/checklist.md (SA 产出)
                                  ├── 延迟读取 .staging/design/cr_report.md (SA CR)
                                  └── 输出 .staging/reviews/qa_report.md (交 PM)
```

QA Agent 通过 `sessions_spawn` 由 PM 激活，是整个流水线的最后一个质量门禁。
