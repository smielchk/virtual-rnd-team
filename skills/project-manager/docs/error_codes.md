# 错误码参考

> **版本**：v1.0  
> **更新日期**：2026-03-23  
> **对应代码版本**：v3.9.0  
> **维护者**：DevOps Agent

---

## 变更历史

| 版本 | 日期 | 变更内容 | 作者 |
|-----|------|---------|------|
| v1.0 | 2026-03-23 | 初始版本 | DevOps Agent |

---

## 错误码分区规范

为避免各 REQ 自定义错误码冲突，统一按以下区间分配：

| 区间 | 范围 | 负责需求 | 用途 |
|------|------|---------|------|
| **通用** | 0-9 | 全局 | 0=成功, 1=参数错误, 5=内部错误 |
| **Session 管理** | 10-19 | REQ-001 | session 注册、状态转换、STUCK 检测 |
| **Retry/重派** | 20-29 | REQ-002 | 失败分类、重试决策、重派、通知 |
| **Phase/阶段** | 30-39 | REQ-003 | 阶段推进、状态恢复、approve 集成 |
| **State/状态文件** | 40-49 | REQ-004 | 字段写入、原子写入、并发、数据迁移 |
| **文档一致性** | 50-59 | REQ-005 | 文档检查、一致性验证 |

---

## 通用错误码 (0-9)

| 错误码 | HTTP 等价 | 说明 | 常见原因 | 解决方法 |
|-------|----------|------|---------|---------|
| **0** | 200 OK | 成功 | - | - |
| **1** | 400 Bad Request | 参数错误 | 缺少必填参数、参数格式错误 | 检查命令参数，使用 `--help` 查看用法 |
| **2** | 404 Not Found | 资源不存在 | 项目不存在、文件不存在 | 确认项目已初始化，检查路径是否正确 |
| **5** | 500 Internal Server Error | 内部错误 | 文件 I/O 错误、异常未捕获 | 查看日志，检查文件权限和磁盘空间 |

### 示例

```bash
# 错误码 1：参数错误
$ pm session-register --repo test
error: the following arguments are required: --session-id, --agent, --phase, --label
Exit code: 1

# 错误码 2：资源不存在
$ pm status --repo non-existent-project
❌ Project 'non-existent-project' not initialized
Exit code: 1
```

---

## Session 管理错误码 (10-19)

| 错误码 | 说明 | 常见原因 | 解决方法 |
|-------|------|---------|---------|
| **10** | session_id 已存在 | 重复调用 `session-register` | 检查是否重复注册，使用不同的 session_id |
| **11** | session_id 不存在 | 操作不存在的 session | 使用 `pm status` 查看现有 session |
| **12** | 状态转换非法 | 从 COMPLETED 转到 RUNNING | 检查 session 当前状态 |
| **13** | STUCK session 无法恢复 | 超时过久或状态异常 | 手动干预或创建新 session |

### 示例

```bash
# 错误码 10：session_id 已存在
$ pm session-register --repo test --session-id "agent:test:1" ...
❌ Session agent:test:1 已存在
Exit code: 1

# 解决方法：使用不同的 session_id
$ pm session-register --repo test --session-id "agent:test:2" ...
✅ 注册成功: agent:test:2
```

---

## Retry/重派错误码 (20-29)

| 错误码 | 说明 | 常见原因 | 解决方法 |
|-------|------|---------|---------|
| **20** | 达到最大重试次数 | retryCount >= MAX_RETRIES(1) | 使用 `pm session-register` 手动重派新任务 |
| **21** | 错误类型不支持重试 | UNKNOWN 类型或不可恢复错误 | 使用 `pm retry-notify` 生成人工通知 |
| **22** | 重派准备失败 | session 状态不正确或参数缺失 | 检查 session 状态和参数 |
| **23** | 通知生成失败 | 输出目录权限不足 | 检查 `.staging/notifications/` 目录权限 |

### 示例

```bash
# 错误码 20：达到最大重试次数
$ pm retry-decide --repo test --session-id "agent:test:1"
{
  "should_retry": false,
  "reason": "retryCount(1) >= MAX_RETRIES(1)"
}
Exit code: 0

# 解决方法：生成人工通知
$ pm retry-notify --repo test --session-id "agent:test:1"
✅ 人工介入通知已生成
```

---

## Phase/阶段错误码 (30-39)

| 错误码 | 说明 | 常见原因 | 解决方法 |
|-------|------|---------|---------|
| **30** | 非法阶段转换 | 不符合阶段顺序 | 检查阶段顺序，按正确流程推进 |
| **31** | 阶段不存在 | 使用了无效的阶段名 | 使用 `pm --help` 查看有效阶段 |
| **32** | 阶段不允许回退 | 尝试回退到前一阶段 | 使用 `--force --reason` 强制回退 |
| **33** | 阶段不允许跳过 | 尝试跳过中间阶段 | 使用 `--force --reason` 强制跳过 |
| **34** | 状态恢复失败 | 检查点不存在或损坏 | 使用 `pm state-recover --dry-run` 检查 |
| **35** | approve 审核失败 | ReviewEngine 检测到问题 | 查看审核报告，修复问题后重试 |

### 阶段顺序

标准阶段顺序：`discovery` → `requirement` → `architect` → `code` → `review` → `approve` → `merge`

### 示例

```bash
# 错误码 30：非法阶段转换
$ pm phase-advance --repo test --phase code
# 当前阶段是 requirement，尝试跳过 architect
❌ 非法阶段转换：requirement → code（需要先完成 architect）
Exit code: 1

# 解决方法 1：按正确顺序推进
$ pm phase-advance --repo test --phase architect

# 解决方法 2：强制跳过（需要说明原因）
$ pm phase-advance --repo test --phase code --force --reason "紧急修复，无需架构设计"

# 错误码 35：审核失败
$ pm approve --repo test --phase requirement
🚨 Review FAILED [requirements] for LOGIN_spec.md
   Score: 0.45
   - 缺少需求 ID 锚点
   - 缺少验收标准
❌ Approval blocked: Review failures detected
Exit code: 1
```

---

## State/状态文件错误码 (40-49)

| 错误码 | 说明 | 常见原因 | 解决方法 |
|-------|------|---------|---------|
| **40** | 文件不存在 | workflow_state.json 未初始化 | 系统将自动初始化，或检查路径配置 |
| **41** | 文件损坏 | JSON 解析失败 | 使用备份恢复或重新初始化 |
| **42** | 磁盘空间不足 | 磁盘满 | 清理磁盘空间 |
| **43** | 文件权限不足 | 无读写权限 | 检查文件权限：`chmod 644 workflow_state.json` |
| **44** | 并发写入冲突 | 多进程同时写入 | 稍后重试或检查锁状态 |
| **45** | 数据迁移失败 | 旧文件缺少新字段 | 查看迁移日志，手动补充字段 |

### 示例

```bash
# 错误码 41：文件损坏
$ pm state-get --repo test
❌ workflow_state.json 损坏: Expecting value: line 1 column 1 (char 0)
💡 提示: 请手动修复文件或重新初始化项目
Exit code: 1

# 解决方法：检查并修复文件
$ cat .staging/workflow_state.json
# 如果内容损坏，可以删除后重新初始化
$ rm .staging/workflow_state.json
$ pm init --repo test
```

---

## 文档一致性错误码 (50-59)

| 错误码 | 说明 | 常见原因 | 解决方法 |
|-------|------|---------|---------|
| **50** | 文档与代码不一致 | CLI 命令与文档描述不符 | 更新文档或代码使其匹配 |
| **51** | 协议缺少 CLI 入口 | SKILL.md 中要求但无对应命令 | 添加 CLI 命令或修改协议描述 |
| **52** | 示例代码不可执行 | 文档中的示例已过时 | 更新示例代码 |
| **53** | 帮助信息缺失 | 命令缺少 --help 信息 | 添加完整的帮助信息 |

---

## 错误码速查表

```
┌─────────────────────────────────────────────────────────────┐
│                     错误码分区速查                            │
├─────────────────────────────────────────────────────────────┤
│  0-9   通用错误                                              │
│        0=成功  1=参数错误  2=资源不存在  5=内部错误          │
├─────────────────────────────────────────────────────────────┤
│  10-19 Session 管理                                          │
│        10=已存在  11=不存在  12=状态非法  13=无法恢复        │
├─────────────────────────────────────────────────────────────┤
│  20-29 Retry/重派                                            │
│        20=重试超限  21=不可重试  22=准备失败  23=通知失败    │
├─────────────────────────────────────────────────────────────┤
│  30-39 Phase/阶段                                            │
│        30=转换非法  31=阶段不存在  32=禁止回退  33=禁止跳过  │
│        34=恢复失败  35=审核失败                              │
├─────────────────────────────────────────────────────────────┤
│  40-49 State/状态文件                                        │
│        40=不存在  41=损坏  42=磁盘满  43=权限不足            │
│        44=并发冲突  45=迁移失败                              │
├─────────────────────────────────────────────────────────────┤
│  50-59 文档一致性                                            │
│        50=不一致  51=缺CLI  52=示例过时  53=帮助缺失        │
└─────────────────────────────────────────────────────────────┘
```

---

## 常见问题排查

### Q1: 收到错误码 1（参数错误）

```bash
# 步骤 1：查看命令帮助
pm <command> --help

# 步骤 2：检查必填参数
# 必填参数通常标记为 (required) 或没有默认值

# 步骤 3：验证参数格式
# session-id 格式: "agent:<type>:subagent:<id>"
# phase 格式: "requirement", "design", "dev", "test"
```

### Q2: 收到错误码 10（session_id 已存在）

```bash
# 步骤 1：查看现有 session
pm status --repo <project> --json | jq '.sessions'

# 步骤 2：使用不同的 session_id
# 如果是重试场景，使用 retry-prepare 自动生成新 ID
pm retry-prepare --repo <project> --session-id <old-id> --original-task "..."
```

### Q3: 收到错误码 35（审核失败）

```bash
# 步骤 1：查看详细错误
pm review --repo <project> --artifact <path> --type <type>

# 步骤 2：根据提示修复问题
# 常见问题：缺少需求 ID、格式不规范、缺少必要章节

# 步骤 3：重新提交审核
pm approve --repo <project> --phase <phase>
```

### Q4: 收到错误码 41（文件损坏）

```bash
# 步骤 1：检查文件内容
cat .staging/workflow_state.json

# 步骤 2：如果内容损坏，尝试恢复
pm state-recover --repo <project>

# 步骤 3：如果无法恢复，重新初始化
rm .staging/workflow_state.json
pm init --repo <project>
```

---

## 最佳实践

1. **始终检查退出码**：脚本中应检查 `$?` 或使用 `set -e`
2. **使用 JSON 输出**：`--json` 参数便于脚本解析
3. **记录错误信息**：将错误输出重定向到日志文件
4. **定期检查状态**：使用 `pm status` 监控项目健康

### 脚本示例

```bash
#!/bin/bash
set -e

PROJECT="my-project"

# 注册 session
if ! pm session-register --repo "$PROJECT" ...; then
    echo "注册失败，退出码: $?"
    exit 1
fi

# 检查审批状态
if pm check --repo "$PROJECT" --phase requirement; then
    echo "需求阶段已审批"
else
    echo "需求阶段未审批，请先完成审批"
    exit 1
fi
```

---

_文档版本: v1.0 | 日期: 2026-03-23_
