# REQ-005: 文档与代码一致性

> 需求编号：REQ-005 | 优先级：P2 | 状态：待开发

---

## 1. 问题描述

### 1.1 问题来源

引用审计文档：[`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) §5.1、§5.3、§7

### 1.2 问题现象

SKILL.md 中的协议是**软约束**而非硬约束，导致：

- PM (LLM) 可能忽略、忘记或不知道要调用某些方法
- 协议要求与代码实现脱节
- CLI 命令入口缺失，完全依赖 LLM 自觉调用

### 1.3 核心问题

```
┌─────────────────────────────────────────────────────────────┐
│                    SKILL.md (协议层)                         │
│   "PM **必须**调用 SessionMonitor.register_session()"       │
│                        ↓                                     │
│              这是软约束，不是硬约束                          │
│                        ↓                                     │
│    PM (LLM) 可以忽略、忘记、或不知道要调用                   │
│                        ↓                                     │
│              可靠性机制完全失效                              │
└─────────────────────────────────────────────────────────────┘
```

### 1.4 AI 代码生成的特点

| 特点 | 表现 |
|-----|------|
| **模块化完成度高** | 每个类的方法实现完整 |
| **集成完成度低** | CLI 入口缺失 |
| **文档完成度高** | SKILL.md 协议描述完整 |
| **代码-文档一致度低** | 协议要求与代码实现脱节 |

---

## 2. 验收标准

### 2.1 文档验收

- [ ] **AC-001**: SKILL.md 明确区分 CLI 命令和 API 调用
- [ ] **AC-002**: SKILL.md 协议要求与实际 CLI 命令一致
- [ ] **AC-003**: CLI 命令速查表完整且准确
- [ ] **AC-004**: 错误码文档完整且准确
- [ ] **AC-005**: 配置选项文档完整且准确

### 2.2 代码验收

- [ ] **AC-006**: CLI 命令帮助信息与文档一致
- [ ] **AC-007**: 代码中的 docstring 与实现一致
- [ ] **AC-008**: 命令参数验证与文档描述一致

### 2.3 一致性验收

- [ ] **AC-009**: SKILL.md 中所有协议都有对应的 CLI 入口或硬约束
- [ ] **AC-010**: 不存在"协议要求但无实现"的协议
- [ ] **AC-011**: CLI 命令命名符合约定规范

### 2.4 可维护性验收

- [ ] **AC-012**: 文档变更流程明确
- [ ] **AC-013**: 代码变更时文档同步更新

---

## 3. 测试用例设计

### 3.1 正常流程测试

#### TC-001: SKILL.md 协议与 CLI 命令映射

**前置条件**：
- 所有 P0/P1 需求已完成

**测试步骤**：
```bash
# 扫描 SKILL.md 中的所有协议要求
grep -n "PM.*必须" skills/project-manager/SKILL.md

# 验证每个协议都有对应的 CLI 命令
# 例如：
# "PM 必须调用 SessionMonitor.register_session()" 
# → 应对应 `pm session-register` 命令
```

**预期结果**：
- 每个协议要求都有对应的 CLI 命令或硬约束实现
- 命令名称与协议描述匹配
- 命令参数与协议要求匹配

**验证点**：
- [ ] 协议映射完整
- [ ] 无遗漏的协议
- [ ] 映射关系准确

---

#### TC-002: CLI 命令帮助信息完整性

**测试步骤**：
```bash
# 测试每个新命令的帮助信息
pm session-register --help
pm session-complete --help
pm session-poll --help
pm session-fail --help
pm session-detect-stuck --help
pm retry-classify --help
pm retry-decide --help
pm retry-prepare --help
pm retry-notify --help
pm phase-advance --help
pm state-get --help
pm state-recover --help
```

**预期结果**：
- 每个命令都有帮助信息
- 帮助信息包含：描述、参数说明、示例
- 参数说明与实际实现一致
- 示例可执行且输出正确

**验证点**：
- [ ] 帮助信息完整
- [ ] 参数描述准确
- [ ] 示例有效

---

#### TC-003: CLI 命令速查表准确性

**前置条件**：
- CLI 命令速查表已创建（如 `docs/cli_quick_reference.md`）

**测试步骤**：
```bash
# 逐条验证速查表中的命令
# 例如：
# `pm session-register --session-id <id> --agent <agent> --phase <phase> --label <label>`

# 实际执行
pm session-register \
  --session-id "test:123" \
  --agent "test-agent" \
  --phase "test" \
  --label "测试"
```

**预期结果**：
- 速查表中的所有命令都可执行
- 命令参数格式正确
- 输出与预期一致

**验证点**：
- [ ] 命令可执行
- [ ] 参数格式正确
- [ ] 输出正确

---

#### TC-004: 错误码文档完整性

**测试步骤**：
```bash
# 验证错误码文档中定义的错误码
# 例如错误码 10 表示 "session_id 已存在"（Session 区间 10-19，见 §4.3）

# 触发该错误
pm session-register \
  --session-id "duplicate" \
  --agent "test" \
  --phase "test" \
  --label "first"

# 再次执行（应该返回错误码 10）
pm session-register \
  --session-id "duplicate" \
  --agent "test" \
  --phase "test" \
  --label "second"
echo $?
```

**预期结果**：
- 返回错误码 10（与 §4.3「Session 管理」表中 session_id 已存在一致）
- 错误信息与文档一致
- 命令退出码为非 0

**验证点**：
- [ ] 错误码正确
- [ ] 错误信息准确
- [ ] 退出码正确

---

#### TC-005: SKILL.md 硬约束标识

**测试步骤**：
```bash
# 检查 SKILL.md 中的协议是否正确标注
# 硬约束：明确使用 "硬约束" 标识或说明"无需 PM 调用"
# 软约束：标注为"需 PM 调用"或"协议要求"

# 验证示例：
# ✅ 正确：
# "approve 命令执行审核（硬约束，PM 只需调用 approve）"
# "PM 必须调用 session-register（软约束，需 PM 调用）"
```

**预期结果**：
- 所有协议都有明确的标识（硬约束/软约束）
- 硬约束确实由代码自动执行，无需 PM 调用
- 软约束都有对应的 CLI 入口

**验证点**：
- [ ] 标识完整
- [ ] 硬约束正确
- [ ] 软约束有 CLI 入口

---

#### TC-006: docstring 与实现一致性

**测试步骤**：
```bash
# 检查关键方法的 docstring
python -c "
from src.core.session_monitor import SessionMonitor
import inspect
print(inspect.getdoc(SessionMonitor.register_session))
"

# 验证 docstring 描述与实际实现一致
# 例如：参数列表、返回值、异常
```

**预期结果**：
- docstring 准确描述方法功能
- 参数列表与实现一致
- 返回值描述准确
- 异常描述准确

**验证点**：
- [ ] docstring 准确
- [ ] 参数一致
- [ ] 返回值准确
- [ ] 异常描述准确

---

### 3.2 边界情况测试

#### TC-007: 文档中包含过时的命令

**测试步骤**：
```bash
# 检查文档中提到的所有命令
grep -r "pm " docs/ skills/ | grep -oE "pm [a-z-]+" | sort -u

# 尝试执行每个命令
for cmd in $(grep -r "pm " docs/ skills/ | grep -oE "pm [a-z-]+" | sort -u); do
  echo "Testing: $cmd --help"
  $cmd --help || echo "Command not found: $cmd"
done
```

**预期结果**：
- 文档中的所有命令都存在
- 不存在过时或废弃的命令

**验证点**：
- [ ] 无过时命令
- [ ] 命令全部可用

---

#### TC-008: 文档中包含未实现的协议

**测试步骤**：
```bash
# 提取 SKILL.md 中的所有协议要求
grep -A 5 "必须" skills/project-manager/SKILL.md

# 验证每个协议都有对应的实现
```

**预期结果**：
- 不存在文档中要求但代码未实现的功能
- 不存在文档中提到但 CLI 中不存在的命令

**验证点**：
- [ ] 无未实现的协议
- [ ] 无缺失的 CLI 命令

---

#### TC-009: 参数验证与文档不一致

**测试步骤**：
```bash
# 文档中说明参数是可选的
pm session-register \
  --session-id "test:123" \
  --agent "test" \
  --phase "test"
# 省略 label 参数

# 检查是否报错或使用默认值
```

**预期结果**：
- 行为与文档描述一致
- 如果文档说"可选"，则可以省略
- 如果文档说"必填"，则省略时报错

**验证点**：
- [ ] 参数验证一致
- [ ] 默认值一致

---

#### TC-010: 示例代码可执行性

**测试步骤**：
```bash
# 从文档中提取示例代码
# 例如 SKILL.md 中的：
# pm session-register --session-id "agent:architect:subagent:12345" ...

# 实际执行
pm session-register \
  --session-id "agent:architect:subagent:12345" \
  --agent "architect-agent" \
  --phase "architect" \
  --label "设计架构文档"
```

**预期结果**：
- 示例代码可执行
- 输出与文档描述一致
- 无需额外配置

**验证点**：
- [ ] 示例可执行
- [ ] 输出一致

---

#### TC-011: 配置选项文档一致性

**测试步骤**：
```bash
# 检查配置文件中的所有选项
cat config/retry_classification.yaml

# 验证文档中对每个选项的描述
```

**预期结果**：
- 配置文件中的所有选项都在文档中有说明
- 文档中的选项描述与实际默认值一致
- 选项类型、范围说明准确

**验证点**：
- [ ] 配置选项文档完整
- [ ] 默认值一致
- [ ] 类型准确

---

#### TC-012: 命令命名约定

**测试步骤**：
```bash
# 列出所有 CLI 命令
pm --help

# 检查命名是否符合约定
# 约定：使用连字符分隔的小写单词，如 session-register
pm session-register  # ✅ 符合约定
pm SessionRegister    # ❌ 不符合约定
```

**预期结果**：
- 所有命令都使用连字符分隔的小写单词
- 命令命名清晰、一致
- 符合约定规范

**验证点**：
- [ ] 命名符合约定
- [ ] 风格一致

---

### 3.3 异常情况测试

#### TC-013: 文档与代码不同步（模拟场景）

**前置条件**：
- 代码修改了某个命令的参数，但文档未更新

**测试步骤**：
```bash
# 假设代码中新增了 --priority 参数
pm session-register --help | grep priority

# 检查文档中是否有该参数的说明
grep -n "priority" docs/cli_quick_reference.md skills/project-manager/SKILL.md
```

**预期结果**：
- 如果代码有变更，文档应同步更新
- 或应明确标识为"新参数，文档待更新"

**验证点**：
- [ ] 文档同步更新
- [ ] 或明确标识待更新

---

#### TC-014: 帮助信息缺失

**测试步骤**：
```bash
# 测试所有命令的帮助信息
for cmd in session-register session-complete session-poll session-fail session-detect-stuck retry-classify retry-decide retry-prepare retry-notify phase-advance state-get state-recover; do
  echo "Testing: pm $cmd --help"
  pm $cmd --help
done
```

**预期结果**：
- 所有命令都有帮助信息
- 帮助信息不为空
- 格式统一

**验证点**：
- [ ] 帮助信息完整
- [ ] 格式统一

---

#### TC-015: 中英文文档不一致

**测试步骤**：
```bash
# 如果存在中英文文档
diff -u <(grep -E "^[A-Z]" docs/cli_quick_reference.md | head -20) \
        <(grep -E "^##" docs/cli_quick_reference_cn.md | head -20)
```

**预期结果**：
- 如果存在多语言文档，内容应一致
- 不存在相互矛盾的说明

**验证点**：
- [ ] 多语言一致
- [ ] 无矛盾

---

#### TC-016: 示例输出过时

**前置条件**：
- 文档中的示例输出格式可能与实际不一致

**测试步骤**：
```bash
# 执行命令
pm status

# 对比文档中的示例输出
# 例如文档中的 JSON 格式与实际输出的格式是否一致
```

**预期结果**：
- 示例输出格式与实际一致
- 字段名称一致
- 数据类型一致

**验证点**：
- [ ] 输出格式一致
- [ ] 字段名称一致

---

#### TC-017: 协议要求的优先级标识

**测试步骤**：
```bash
# 检查 SKILL.md 中的协议是否有优先级标识
# 例如：
# [P0] PM 必须调用 session-register
# [P1] 建议调用 retry-classify
# [P2] 可选调用 session-detect-stuck
```

**预期结果**：
- P0 协议必须有 CLI 入口
- P1 协议应有 CLI 入口或明确说明不适用
- P2 协议可以灵活处理

**验证点**：
- [ ] 优先级标识清晰
- [ ] 实现符合优先级

---

#### TC-018: 文档版本管理

**测试步骤**：
```bash
# 检查文档是否有版本信息
head -20 skills/project-manager/SKILL.md docs/cli_quick_reference.md

# 检查文档是否有更新历史
tail -20 skills/project-manager/SKILL.md
```

**预期结果**：
- 文档有版本号
- 文档有更新日期
- 文档有变更记录

**验证点**：
- [ ] 版本信息完整
- [ ] 变更记录完整

---

## 4. 实现要点

### 4.1 SKILL.md 协议标注规范

在 SKILL.md 中明确标注协议类型：

```markdown
## 协议说明

### 硬约束（无需 PM 调用）

- **审核执行**：`approve` 命令自动执行审核，PM 只需调用 `pm approve --phase <phase>`
- **产出物发现**：`approve` 命令自动发现产出物，无需 PM 手动指定

### 软约束（需 PM 调用）

- [P0] **Session 注册**：PM 派发子任务后必须调用 `pm session-register`
- [P0] **Session 完成**：子任务完成后必须调用 `pm session-complete`
- [P0] **Session 失败**：子任务失败时必须调用 `pm session-fail`
- [P0] **失败分类**：任务失败后必须调用 `pm retry-classify`
- [P1] **阶段推进**：审核通过后应调用 `pm phase-advance`（或使用 approve 自动推进）
- [P2] **STUCK 检测**：定期调用 `pm session-detect-stuck`（可选）
```

### 4.2 CLI 命令速查表

创建 `docs/cli_quick_reference.md`：

```markdown
# CLI 命令速查表

> 版本：v1.0 | 更新日期：2026-03-23

## Session 管理

### session-register - 注册子任务

```bash
pm session-register \
  --session-id <session-id> \
  --agent <agent-type> \
  --phase <phase> \
  --label <task-label> \
  --summary <task-summary>
```

**参数**：
- `--session-id` (必填)：子任务 session ID
- `--agent` (必填)：执行任务的 agent 类型
- `--phase` (必填)：所属阶段
- `--label` (必填)：任务标签
- `--summary` (可选)：任务摘要

**示例**：
```bash
pm session-register \
  --session-id "agent:architect:subagent:12345" \
  --agent "architect-agent" \
  --phase "architect" \
  --label "设计架构文档" \
  --summary "为 PRD 创建架构设计"
```

**返回**：
```json
{
  "status": "success",
  "session_id": "agent:architect:subagent:12345",
  "registered_at": 1711234567.123
}
```

### session-complete - 标记任务完成

```bash
pm session-complete \
  --session-id <session-id> \
  --artifacts <file1> <file2> ...
```

**参数**：
- `--session-id` (必填)：子任务 session ID
- `--artifacts` (可选)：产出物路径列表

**示例**：
```bash
pm session-complete \
  --session-id "agent:architect:subagent:12345" \
  --artifacts "docs/architecture/api_design.md" "docs/architecture/db_schema.md"
```

...

## 失败重派

### retry-classify - 失败分类

```bash
pm retry-classify --session-id <session-id>
```

...

## 阶段管理

### phase-advance - 推进阶段

```bash
pm phase-advance \
  --phase <target-phase> \
  --session-id <current-session-id>
```

...

## 状态查询

### state-get - 获取当前状态

```bash
pm state-get [--format json|summary]
```

...
```

### 4.3 错误码文档

创建 `docs/error_codes.md`：

```markdown
# 错误码参考

> 版本：v1.1 | 更新日期：2026-03-23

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

## 通用错误码 (0-9)

| 错误码 | HTTP 等价 | 说明 | 常见原因 |
|-------|----------|------|---------|
| 0 | 200 OK | 成功 | - |
| 1 | 400 Bad Request | 参数错误 | 缺少必填参数、参数格式错误 |
| 5 | 500 Internal Server Error | 内部错误 | 文件 I/O 错误、异常未捕获 |

## Session 管理错误码 (10-19)

| 错误码 | 说明 | 解决方法 |
|-------|------|---------|
| 10 | session_id 已存在 | 检查是否重复注册 |
| 11 | session_id 不存在 | 检查 session_id 是否正确 |
| 12 | 状态转换非法 | 使用 `pm status` 查看当前状态 |
| 13 | STUCK session 无法恢复 | 检查 session 详情或手动干预 |

## Retry/重派错误码 (20-29)

| 错误码 | 说明 | 解决方法 |
|-------|------|---------|
| 20 | 达到最大重试次数 | 使用 `pm session-register` 手动重派 |
| 21 | 错误类型不支持重试 | 使用 `pm retry-notify` 生成人工通知 |
| 22 | 重派准备失败 | 检查 session 状态和参数 |
| 23 | 通知生成失败 | 检查输出目录权限 |

## Phase/阶段错误码 (30-39)

| 错误码 | 说明 | 解决方法 |
|-------|------|---------|
| 30 | 非法阶段转换 | 检查阶段顺序或使用 `--force` |
| 31 | 阶段不存在 | 使用 `pm --help` 查看有效阶段 |
| 32 | 阶段不允许回退 | 使用 `--force --reason` 强制回退 |
| 33 | 阶段不允许跳过 | 使用 `--force --reason` 强制跳过 |
| 34 | 状态恢复失败 | 使用 `pm state-recover --dry-run` 检查 |
| 35 | approve 审核失败 | 查看审核报告，修复问题后重试 |

## State/状态文件错误码 (40-49)

| 错误码 | 说明 | 解决方法 |
|-------|------|---------|
| 40 | 文件不存在 | 系统将自动初始化，或检查路径配置 |
| 41 | 文件损坏（JSON 解析失败） | 使用备份恢复或重新初始化 |
| 42 | 磁盘空间不足 | 清理磁盘空间 |
| 43 | 文件权限不足 | 检查文件权限 |
| 44 | 并发写入冲突 | 稍后重试或检查锁状态 |
| 45 | 数据迁移失败（旧文件缺字段） | 查看迁移日志，手动补充字段 |

## 文档一致性错误码 (50-59)

| 错误码 | 说明 | 解决方法 |
|-------|------|---------|
| 50 | 文档与代码不一致 | 更新文档或代码使其匹配 |
```

### 4.4 代码 docstring 规范

确保代码中的 docstring 与实现一致：

```python
def register_session(self, session_id: str, agent: str, phase: str, label: str, summary: str = ""):
    """
    注册新的子任务 session
    
    Args:
        session_id (str): 子任务 session ID，格式为 "agent:<type>:subagent:<id>"
        agent (str): 执行任务的 agent 类型，如 "architect-agent"
        phase (str): 所属阶段，如 "architect", "code", "review"
        label (str): 任务标签，用于标识任务
        summary (str, optional): 任务摘要。默认为空字符串。
    
    Returns:
        dict: 包含注册结果，格式：
            {
                "status": "success",
                "session_id": "agent:architect:subagent:12345",
                "registered_at": 1711234567.123
            }
    
    Raises:
        ValueError: 当 session_id 已存在时
        ValueError: 当必填参数为空时
        IOError: 当 workflow_state.json 写入失败时
    
    Example:
        >>> wf.session_monitor.register_session(
        ...     session_id="agent:architect:subagent:12345",
        ...     agent="architect-agent",
        ...     phase="architect",
        ...     label="设计架构文档",
        ...     summary="为 PRD 创建架构设计"
        ... )
        {
            "status": "success",
            "session_id": "agent:architect:subagent:12345",
            "registered_at": 1711234567.123
        }
    """
    # 实现...
```

### 4.5 命令帮助信息规范

统一的帮助信息格式：

```python
# main.py 中的命令定义

session_register_parser = subparsers.add_parser(
    "session-register",
    help="注册新的子任务 session",
    description="""
    注册新的子任务 session，用于追踪子任务生命周期。
    
    PM 在派发子任务后必须调用此命令，以启动 session 追踪。
    
    示例：
      pm session-register --session-id "agent:architect:subagent:12345" \\
        --agent "architect-agent" --phase "architect" --label "设计架构文档"
    """
)
session_register_parser.add_argument(
    "--session-id",
    required=True,
    help="子任务 session ID，格式为 'agent:<type>:subagent:<id>'"
)
session_register_parser.add_argument(
    "--agent",
    required=True,
    help="执行任务的 agent 类型，如 'architect-agent'"
)
session_register_parser.add_argument(
    "--phase",
    required=True,
    help="所属阶段，如 'architect', 'code', 'review'"
)
session_register_parser.add_argument(
    "--label",
    required=True,
    help="任务标签，用于标识任务"
)
session_register_parser.add_argument(
    "--summary",
    default="",
    help="任务摘要（可选）"
)
```

### 4.6 文档变更流程

定义文档更新流程：

```markdown
## 文档更新流程

### 何时更新文档

以下情况必须更新文档：

1. 新增 CLI 命令
2. 修改命令参数
3. 修改命令行为或返回值
4. 修改错误码或错误信息
5. 修改配置选项
6. 修改 SKILL.md 协议

### 更新检查清单

- [ ] 更新 SKILL.md 中的协议说明
- [ ] 更新 CLI 命令速查表
- [ ] 更新错误码文档
- [ ] 更新命令帮助信息
- [ ] 更新 docstring
- [ ] 更新文档版本号
- [ ] 添加变更记录

### 变更记录格式

```markdown
## 变更历史

### v1.1 (2026-03-24)

- 新增 `session-fail` 命令
- 修改 `session-register` 的 `--summary` 参数为可选
- 新增错误码 4（状态转换非法）

### v1.0 (2026-03-23)

- 初始版本
```
```

### 4.7 文档版本管理

在文档头部添加版本信息：

```markdown
# CLI 命令速查表

> **版本**：v1.0  
> **更新日期**：2026-03-23  
> **对应代码版本**：feat/reliability-6steps  
> **维护者**：Code Review

---

## 变更历史

| 版本 | 日期 | 变更内容 | 作者 |
|-----|------|---------|------|
| v1.0 | 2026-03-23 | 初始版本 | Code Review |
```

---

## 5. 依赖关系

### 5.1 前置依赖

- **REQ-001**: SessionMonitor CLI 集成（文档需要反映该需求实现）
- **REQ-002**: RetryDispatcher CLI 集成（文档需要反映该需求实现）
- **REQ-003**: advance_phase() 工作流集成（文档需要反映该需求实现）
- **REQ-004**: workflow_state 新字段写入完善（文档需要反映该需求实现）

### 5.2 后置依赖

- **无**：本需求是文档优化，不依赖其他需求

---

## 6. 风险评估

### 6.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 文档与代码不同步 | 高 | 中 | 将文档更新纳入 Definition of Done |
| 文档更新遗漏 | 中 | 中 | 使用检查清单、自动化检测 |
| 文档格式不统一 | 中 | 低 | 制定规范、模板化 |

### 6.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 用户无法正确使用命令 | 中 | 中 | 完善示例、提供教程 |
| 协议理解偏差 | 中 | 低 | 使用标准术语、清晰说明 |

### 6.3 实施风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 文档工作量被低估 | 中 | 中 | 预留足够时间、持续更新 |
| 多语言文档维护成本高 | 低 | 低 | 优先保证单一语言文档质量 |

---

## 7. 验收检查清单

### 7.1 文档验收

- [ ] SKILL.md 协议标注完整
- [ ] CLI 命令速查表完整且准确
- [ ] 错误码文档完整
- [ ] 所有文档版本号正确

### 7.2 一致性验收

- [ ] 所有协议都有对应的 CLI 入口或硬约束
- [ ] 命令帮助信息与文档一致
- [ ] docstring 与实现一致
- [ ] 示例代码可执行

### 7.3 可维护性验收

- [ ] 文档更新流程明确
- [ ] 变更检查清单完成
- [ ] 变更记录完整

### 7.4 测试验收

- [ ] 所有正常流程测试（TC-001 ~ TC-006）通过
- [ ] 所有边界情况测试（TC-007 ~ TC-012）通过
- [ ] 所有异常情况测试（TC-013 ~ TC-018）通过

---

## 8. 交付物

1. **文档**：
   - `skills/project-manager/SKILL.md`（更新协议标注）
   - `docs/cli_quick_reference.md`（新建）
   - `docs/error_codes.md`（新建）
   - `docs/documentation_update_flow.md`（新建）

2. **代码**：
   - `src/main.py`（更新命令帮助信息）
   - `src/core/*.py`（更新 docstring）

3. **工具**：
   - `scripts/check_documentation.py`（文档一致性检查脚本，可选）

---

_需求编号: REQ-005 | 版本: v1.0 | 日期: 2026-03-23_
