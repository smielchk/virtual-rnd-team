# REQ-004: workflow_state 新字段写入完善

> 需求编号：REQ-004 | 优先级：P1 | 状态：待开发
> 
> **边界说明**：REQ-004 聚焦于 `advance_phase()` 内部的**字段写入与一致性**（原子写入、并发安全、checkpoint 格式、数据迁移、异常恢复）。CLI 入口设计和 approve 集成由 REQ-003 负责。本文档不重复 REQ-003 的 CLI 命令设计，需要时以交叉引用方式指向 REQ-003 §4.1。

### 1.1 问题来源

引用审计文档：[`07_reliability_integration_audit.md`](../analysis/07_reliability_integration_audit.md) §4.4

### 1.2 问题现象

Step 6 新增的字段在 `_load_state()` 中有初始化，但主流程不会写入，导致：

- 这些字段始终保持初始值
- 状态恢复机制无法工作
- 审计追踪缺失

### 1.3 未写入的字段

| 字段 | 初始化位置 | 写入位置 | 写入触发条件 |
|-----|-----------|---------|-------------|
| `current_phase` | workflow.py:112/143 | `advance_phase()` | ❌ 方法未调用 |
| `current_session_id` | workflow.py:113/143 | `advance_phase()` | ❌ 方法未调用 |
| `checkpoints` | workflow.py:115/143 | `advance_phase()` | ❌ 方法未调用 |

### 1.4 代码位置

- 初始化：`src/core/workflow.py:112-115, 143-145`
- 应写入位置：`src/core/workflow.py:428-598`（advance_phase 方法）

---

## 2. 验收标准

### 2.1 功能验收

- [ ] **AC-001**: `current_phase` 字段在阶段推进时正确写入
- [ ] **AC-002**: `current_session_id` 字段在阶段推进时正确写入
- [ ] **AC-003**: `checkpoints` 数组在每次阶段推进时新增记录
- [ ] **AC-004**: 所有写入操作具备原子性（不破坏文件完整性）

### 2.2 数据验收

- [ ] **AC-005**: `current_phase` 始终反映当前阶段
- [ ] **AC-006**: `current_session_id` 始终反映当前执行的 session
- [ ] **AC-007**: `checkpoints` 记录包含完整的元数据
- [ ] **AC-008**: `checkpoints` 按时间戳排序（最早的在前）

### 2.3 一致性验收

- [ ] **AC-009**: 字段值与实际状态一致
- [ ] **AC-010**: 读取时能正确获取最新的写入值
- [ ] **AC-011**: 并发写入时数据不损坏

### 2.4 异常验收

- [ ] **AC-012**: 写入失败有明确的错误处理
- [ ] **AC-013**: 写入失败不破坏原有数据
- [ ] **AC-014**: 无效值被验证和拒绝

---

## 3. 测试用例设计

### 3.1 正常流程测试

#### TC-001: current_phase 字段写入

**前置条件**：
- workflow_state.json 存在
- current_phase 初始值为 "discovery"

**测试步骤**：
```bash
# 执行阶段推进
pm phase-advance --phase architect --session-id "agent:pm:main"

# 验证字段写入
cat .staging/workflow_state.json | jq '.current_phase'
```

**预期结果**：
- 命令返回成功
- `current_phase` 值为 "architect"
- 与 phase-advance 的目标阶段一致

**验证点**：
- [ ] 字段值正确
- [ ] 与命令参数一致
- [ ] JSON 格式正确

---

#### TC-002: current_session_id 字段写入

**前置条件**：
- workflow_state.json 存在

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:custom:123"

cat .staging/workflow_state.json | jq '.current_session_id'
```

**预期结果**：
- `current_session_id` 值为 "agent:pm:custom:123"
- 与 phase-advance 的 session-id 参数一致

**验证点**：
- [ ] 字段值正确
- [ ] 支持自定义 session_id

---

#### TC-003: checkpoints 数组新增记录

**前置条件**：
- workflow_state.json 存在
- checkpoints 数组初始为空或有历史记录

**测试步骤**：
```bash
# 第一次推进
pm phase-advance --phase architect --session-id "agent:pm:main"

# 第二次推进
pm phase-advance --phase code --session-id "agent:pm:main"

# 验证 checkpoints
cat .staging/workflow_state.json | jq '.checkpoints | length'
cat .staging/workflow_state.json | jq '.checkpoints'
```

**预期结果**：
- checkpoints 数组长度为 2
- 每个 checkpoint 包含：
  ```json
  [
    {
      "checkpoint_id": "cp_20260323_123456",
      "phase": "architect",
      "timestamp": 1711234567.123,
      "session_id": "agent:pm:main",
      "context": {}
    },
    {
      "checkpoint_id": "cp_20260323_234567",
      "phase": "code",
      "timestamp": 1711235678.456,
      "session_id": "agent:pm:main",
      "context": {}
    }
  ]
  ```
- 记录按时间戳排序

**验证点**：
- [ ] 数组正确增长
- [ ] 每个记录完整
- [ ] 排序正确

---

#### TC-004: checkpoint 包含上下文信息

**前置条件**：
- workflow_state.json 存在

**测试步骤**：
```bash
pm phase-advance \
  --phase architect \
  --session-id "agent:pm:main" \
  --context '{"pr_url": "https://github.com/xxx/pr/123", "branch": "feature-xyz"}'

cat .staging/workflow_state.json | jq '.checkpoints[-1].context'
```

**预期结果**：
- checkpoint 的 context 字段包含：
  ```json
  {
    "pr_url": "https://github.com/xxx/pr/123",
    "branch": "feature-xyz"
  }
  ```

**验证点**：
- [ ] context 正确保存
- [ ] JSON 格式正确
- [ ] 支持嵌套结构

---

#### TC-005: 通过 approve 自动写入

**前置条件**：
- 当前阶段为 "review"
- review 审核通过

**测试步骤**：
```bash
pm approve --phase review

cat .staging/workflow_state.json | jq '{current_phase, current_session_id}'
```

**预期结果**：
- `current_phase` 更新为 "approve"（下一阶段）
- `current_session_id` 更新为执行 approve 的 session
- 新增 checkpoint

**验证点**：
- [ ] approve 触发写入
- [ ] 字段正确更新
- [ ] checkpoint 记录

---

#### TC-006: 读取最新写入值

**前置条件**：
- 多次阶段推进已执行

**测试步骤**：
```bash
# 推进多次
pm phase-advance --phase architect --session-id "agent:pm:main"
pm phase-advance --phase code --session-id "agent:pm:main"

# 读取当前状态
pm state-get
```

**预期结果**：
- `state-get` 返回的 `current_phase` 为 "code"
- 返回值与 workflow_state.json 中的值一致

**验证点**：
- [ ] 读取一致
- [ ] 反映最新状态

---

### 3.2 边界情况测试

#### TC-007: 写入空值

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id ""
```

**预期结果**：
- 命令返回错误（或使用默认值）
- 错误信息指出 session_id 不能为空
- workflow_state.json 不被修改（或使用默认值）

**验证点**：
- [ ] 参数验证
- [ ] 错误处理正确

---

#### TC-008: 写入超长值

**测试步骤**：
```bash
pm phase-advance \
  --phase architect \
  --session-id "$(python -c 'print("x" * 10000)')"
```

**预期结果**：
- 命令正常执行（或根据设计限制长度）
- 字段值正确保存（或截断）
- 不会导致系统崩溃

**验证点**：
- [ ] 处理超长输入
- [ ] 系统稳定

---

#### TC-009: 写入特殊字符

**测试步骤**：
```bash
pm phase-advance \
  --phase architect \
  --session-id "agent:test:特殊字符:🚀"
```

**预期结果**：
- 命令正常执行
- 字段值正确保存（UTF-8 编码）
- JSON 格式正确

**验证点**：
- [ ] 支持特殊字符
- [ ] JSON 编码正确

---

#### TC-010: checkpoint 历史记录数量限制

**前置条件**：
- 已有 100 个 checkpoint 记录

**测试步骤**：
```bash
pm phase-advance --phase next --session-id "agent:pm:main"

cat .staging/workflow_state.json | jq '.checkpoints | length'
```

**预期结果**：
- checkpoint 数量不超过限制（如 100 或 1000）
- 旧的记录被清理
- 最新的记录保留

**验证点**：
- [ ] 历史记录限制
- [ ] 清理策略正确

---

#### TC-011: 并发写入同一字段

**前置条件**：
- 使用并发测试工具

**测试步骤**：
```bash
# 并发执行两次推进（不同目标）
pm phase-advance --phase architect --session-id "agent:pm:1" &
pm phase-advance --phase architect --session-id "agent:pm:2" &
wait

cat .staging/workflow_state.json | jq '.current_session_id'
```

**预期结果**：
- 仅一个命令成功
- current_session_id 为其中一个值（非混合数据）
- 无数据损坏

**验证点**：
- [ ] 并发安全
- [ ] 数据一致性

---

#### TC-012: 写入无效的 phase 值

**测试步骤**：
```bash
pm phase-advance --phase "invalid_phase" --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- workflow_state.json 不被修改
- 错误信息列出有效阶段

**验证点**：
- [ ] 值验证
- [ ] 错误信息有用

---

### 3.3 异常情况测试

#### TC-013: 文件写入权限不足

**前置条件**：
- workflow_state.json 权限为只读（chmod 444）

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- 错误信息指出权限不足
- 建议修复权限或使用其他路径

**验证点**：
- [ ] 错误处理优雅
- [ ] 错误信息明确

---

#### TC-014: 磁盘空间不足

**前置条件**：
- 模拟磁盘空间不足

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误
- 原有 workflow_state.json 不被损坏
- 错误信息指出磁盘空间不足

**验证点**：
- [ ] 原子写入
- [ ] 错误恢复

---

#### TC-015: JSON 序列化失败

**前置条件**：
- context 参数包含不可序列化的对象

**测试步骤**：
```bash
pm phase-advance \
  --phase architect \
  --session-id "agent:pm:main" \
  --context '{"binary": "\x00\x01\x02"}'
```

**预期结果**：
- 命令返回错误
- workflow_state.json 不被修改
- 错误信息指出序列化失败

**验证点**：
- [ ] 验证输入
- [ ] 错误处理正确

---

#### TC-016: 写入过程中断（进程被杀）

**前置条件**：
- 模拟写入过程中进程被杀

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main" &
# 立即杀掉进程
kill -9 $!

# 检查文件完整性
cat .staging/workflow_state.json | jq .
```

**预期结果**：
- workflow_state.json 要么是旧状态，要么是新状态
- 不会出现部分写入或损坏

**验证点**：
- [ ] 原子写入
- [ ] 数据完整性

---

#### TC-017: 读取时遇到损坏的 JSON

**前置条件**：
- workflow_state.json 包含无效 JSON

**测试步骤**：
```bash
# 读取当前状态
pm state-get

# 尝试推进
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 读取返回错误
- 推进命令返回错误或提示备份并重建
- 提供修复建议

**验证点**：
- [ ] 错误检测
- [ ] 恢复建议

---

#### TC-018: 字段类型错误

**前置条件**：
- workflow_state.json 中 current_phase 为数字而非字符串

**测试步骤**：
```bash
pm phase-advance --phase architect --session-id "agent:pm:main"
```

**预期结果**：
- 命令返回错误或自动修复
- 修复后类型正确

**验证点**：
- [ ] 类型验证
- [ ] 自动修复（如适用）

---

## 4. 实现要点

### 4.1 原子写入策略

使用原子写入确保数据完整性：

```python
import os
import json
import tempfile

def atomic_write_json(filepath, data):
    """原子写入 JSON 文件"""
    # 1. 写入临时文件
    temp_fd, temp_path = tempfile.mkstemp(
        dir=os.path.dirname(filepath),
        prefix='.tmp_',
        suffix='.json'
    )
    
    try:
        with os.fdopen(temp_fd, 'w') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # 2. 原子重命名（POSIX 保证原子性）
        os.rename(temp_path, filepath)
    except Exception:
        # 清理临时文件
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        raise
```

### 4.2 字段写入逻辑

```python
def advance_phase(self, new_phase, session_id, context=None):
    """推进阶段并写入字段"""
    # 1. 验证阶段转换
    if not self._validate_transition(self.state["current_phase"], new_phase):
        raise ValueError(f"Invalid phase transition: {self.state['current_phase']} → {new_phase}")
    
    # 2. 创建 checkpoint
    checkpoint = {
        "checkpoint_id": f"cp_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "phase": new_phase,
        "timestamp": time.time(),
        "session_id": session_id,
        "context": context or {},
        "active_sessions": self._get_active_sessions()
    }
    
    # 3. 更新字段
    old_phase = self.state["current_phase"]
    self.state["current_phase"] = new_phase
    self.state["current_session_id"] = session_id
    self.state["checkpoints"].append(checkpoint)
    
    # 4. 限制 checkpoint 历史
    max_checkpoints = 100
    if len(self.state["checkpoints"]) > max_checkpoints:
        self.state["checkpoints"] = self.state["checkpoints"][-max_checkpoints:]
    
    # 5. 更新阶段状态
    if old_phase in self.state["phases"]:
        self.state["phases"][old_phase]["status"] = "COMPLETED"
        self.state["phases"][old_phase]["completed_at"] = time.time()
    
    if new_phase not in self.state["phases"]:
        self.state["phases"][new_phase] = {}
    self.state["phases"][new_phase]["status"] = "IN_PROGRESS"
    self.state["phases"][new_phase]["started_at"] = time.time()
    
    # 6. 原子写入
    self._save_state()
    
    return {
        "previous_phase": old_phase,
        "new_phase": new_phase,
        "checkpoint_id": checkpoint["checkpoint_id"],
        "advanced_at": checkpoint["timestamp"]
    }
```

### 4.3 字段验证

```python
def validate_phase(value):
    """验证 phase 值"""
    valid_phases = ["discovery", "architect", "code", "review", "approve", "merge"]
    if value not in valid_phases:
        raise ValueError(f"Invalid phase: {value}. Must be one of {valid_phases}")
    return value

def validate_session_id(value):
    """验证 session_id 值"""
    if not value or not value.strip():
        raise ValueError("session_id cannot be empty")
    if len(value) > 1000:
        raise ValueError("session_id too long (max 1000 characters)")
    return value

def validate_context(value):
    """验证 context 值"""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("context must be a dictionary")
    # 检查是否可序列化
    try:
        json.dumps(value)
    except (TypeError, ValueError) as e:
        raise ValueError(f"context is not JSON serializable: {e}")
    return value
```

### 4.4 并发安全

使用文件锁确保并发安全：

```python
import fcntl

class WorkflowManager:
    def _acquire_lock(self):
        """获取文件锁"""
        lock_path = self.state_path + ".lock"
        self.lock_file = open(lock_path, 'w')
        fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_EX)
    
    def _release_lock(self):
        """释放文件锁"""
        if self.lock_file:
            fcntl.flock(self.lock_file.fileno(), fcntl.LOCK_UN)
            self.lock_file.close()
            self.lock_file = None
    
    def _save_state(self):
        """保存状态（带锁）"""
        self._acquire_lock()
        try:
            atomic_write_json(self.state_path, self.state)
        finally:
            self._release_lock()
```

### 4.5 Checkpoint 清理策略

```python
def cleanup_old_checkpoints(checkpoints, max_count=100, max_age_days=30):
    """清理旧的 checkpoint 记录"""
    now = time.time()
    max_age_seconds = max_age_days * 24 * 3600
    
    # 过滤：保留最近 N 条 + 30 天内的记录
    recent = checkpoints[-max_count:]
    within_age = [
        cp for cp in checkpoints
        if now - cp["timestamp"] < max_age_seconds
    ]
    
    # 取并集（去重）
    checkpoint_ids = set()
    result = []
    for cp in list(recent) + list(within_age):
        if cp["checkpoint_id"] not in checkpoint_ids:
            checkpoint_ids.add(cp["checkpoint_id"])
            result.append(cp)
    
    # 按时间排序
    result.sort(key=lambda x: x["timestamp"])
    
    return result
```

### 4.6 写入失败后的重试与恢复

当 `advance_phase()` 写入 `workflow_state.json` 失败时，系统应提供以下恢复能力：

| 失败类型 | 错误码 | 自动处理 | 人工恢复方式 |
|---------|-------|---------|------------|
| **权限不足** | 43 | ❌ 不自动重试 | 修复文件权限后重新执行 `pm phase-advance` |
| **磁盘空间不足** | 42 | ❌ 不自动重试 | 清理磁盘空间后重新执行 `pm phase-advance` |
| **并发写入冲突** | 44 | ✅ 自动重试 3 次（间隔 100ms） | 等待其他进程释放锁后重试 |
| **JSON 序列化失败** | 5 | ❌ 不自动重试 | 检查 context 参数内容，修正后重试 |
| **进程中断** | 5 | ✅ 原子写入保证（下次加载时数据完整） | 检查文件完整性，必要时用备份恢复 |

**恢复流程**：
```python
def advance_phase_with_recovery(self, new_phase, session_id, context=None):
    """带恢复能力的阶段推进"""
    for attempt in range(3):
        try:
            return self.advance_phase(new_phase, session_id, context)
        except IOError as e:
            if attempt < 2 and "Permission denied" not in str(e):
                time.sleep(0.1 * (attempt + 1))  # 指数退避
                continue
            # 最后一次失败或权限错误，提供恢复指引
            raise RecoveryNeededError(
                f"阶段推进写入失败（尝试 {attempt+1}/3）: {e}",
                recovery_hint=f"请检查 {self.state_path} 的权限和磁盘空间，"
                            f"然后重新执行: pm phase-advance --phase {new_phase} "
                            f"--session-id {session_id}",
                error_code=43 if "Permission" in str(e) else 42
            )
```

> 注：自动重试仅针对瞬时错误（如并发冲突）。权限、磁盘空间等需要人工介入的错误不自动重试，而是提供明确的恢复指引。

### 4.7 旧文件数据迁移策略

当 `workflow_state.json` 或 `session_registry.json` 为旧版本、缺少新增字段时：

| 缺失字段 | 默认值 | 迁移时机 | 说明 |
|---------|-------|---------|------|
| `current_phase` | `"discovery"` | 首次加载（`_load_state`） | 与 SKILL.md 初始阶段一致 |
| `current_session_id` | `null` | 首次加载 | 需要后续 `phase-advance` 填充 |
| `checkpoints` | `[]` | 首次加载 | 空数组，后续推进时自动填充 |
| `phases.<name>.started_at` | `null` | 首次加载 | 无需回填，阶段推进时写入 |
| `phases.<name>.completed_at` | `null` | 首次加载 | 无需回填 |
| `sessions` | `{}` | 首次加载 | 与 session_registry.json 独立 |

**迁移逻辑**（在 `_load_state()` 中执行）：
```python
def _migrate_state(self, state):
    """确保 state 包含所有必需字段"""
    MIGRATION_DEFAULTS = {
        "current_phase": "discovery",
        "current_session_id": None,
        "checkpoints": [],
        "phases": {},
        "sessions": {}
    }
    for key, default in MIGRATION_DEFAULTS.items():
        if key not in state:
            state[key] = copy.deepcopy(default)
            logger.warning(f"迁移: workflow_state.json 缺少字段 '{key}'，已初始化为默认值")
    return state
```

> 迁移为**静默自动执行**，首次加载时补全缺失字段并记录 warning 日志。不修改原文件，仅影响内存中的 state 对象；下次 `advance_phase()` 写入时，迁移后的完整 state 会持久化。

### 4.8 与 REQ-003 的集成

确保 REQ-003 中的 `advance_phase()` 调用时，字段正确写入：

```python
# REQ-003: phase-advance 命令
def handle_phase_advance(args):
    wf = WorkflowManager.load()
    
    # 解析 context
    context = json.loads(args.context) if args.context else {}
    
    # 调用 advance_phase（REQ-004 实现字段写入）
    result = wf.advance_phase(
        new_phase=args.phase,
        session_id=args.session_id,
        context=context
    )
    
    # REQ-004 保证字段已写入
    assert wf.state["current_phase"] == args.phase
    assert wf.state["current_session_id"] == args.session_id
    assert len(wf.state["checkpoints"]) > 0
    
    return result
```

---

## 5. 依赖关系

### 5.1 前置依赖

- **REQ-003**: advance_phase() 工作流集成
  - 字段写入依赖 advance_phase() 被调用
  - 需要有触发写入的入口

### 5.2 后置依赖

以下需求依赖本需求：
- **REQ-005**: 文档与代码一致性（需要实现完成后更新文档）

---

## 6. 风险评估

### 6.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 并发写入导致数据损坏 | 中 | 高 | 文件锁 + 原子写入 |
| checkpoint 历史过多影响性能 | 低 | 低 | 限制历史数量、定期清理 |
| 写入失败导致状态不一致 | 低 | 高 | 原子写入、事务性操作 |
| 字段验证过严影响灵活性 | 中 | 低 | 提供配置选项 |

### 6.2 业务风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 旧数据迁移问题 | 中 | 中 | 提供迁移脚本、向后兼容 |
| 字段含义不明确 | 低 | 低 | 完善文档、字段注释 |

### 6.3 实施风险

| 风险 | 概率 | 影响 | 缓解措施 |
|-----|------|------|---------|
| 与 REQ-003 实现冲突 | 低 | 高 | 统一设计、Code Review |
| 测试覆盖不足 | 中 | 高 | TDD 开发、要求 90%+ 覆盖率 |

---

## 7. 验收检查清单

### 7.1 功能验收

- [ ] `current_phase` 字段正确写入
- [ ] `current_session_id` 字段正确写入
- [ ] `checkpoints` 数组正确更新
- [ ] 所有字段值验证正确

### 7.2 测试验收

- [ ] 所有正常流程测试（TC-001 ~ TC-006）通过
- [ ] 所有边界情况测试（TC-007 ~ TC-012）通过
- [ ] 所有异常情况测试（TC-013 ~ TC-018）通过
- [ ] 单元测试覆盖率 ≥ 90%（数据层关键）
- [ ] 并发测试通过

### 7.3 数据验收

- [ ] 原子写入验证通过
- [ ] 并发安全验证通过
- [ ] 数据一致性验证通过

### 7.4 性能验收

- [ ] 单次写入操作 < 100ms
- [ ] 100 个 checkpoint 时读取 < 50ms

---

## 8. 交付物

1. **代码**：
   - `src/core/workflow.py`（advance_phase 方法实现字段写入）
   - `src/utils/atomic_write.py`（原子写入工具，如新建）

2. **测试**：
   - `tests/test_workflow_state_fields.py`（单元测试）
   - `tests/integration/test_atomic_write.py`（原子写入测试）
   - `tests/stress/test_concurrent_write.py`（并发测试）

3. **文档**：
   - 字段规范文档
   - 原子写入机制说明

---

_需求编号: REQ-004 | 版本: v1.0 | 日期: 2026-03-23_
