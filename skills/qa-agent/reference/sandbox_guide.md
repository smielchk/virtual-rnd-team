# 沙箱操作指南

> **来源**: PRD §4.10、现有 qa_sandbox 机制、Harness Engineering
> **关联 REQ**: REQ-100 ~ REQ-103

---

## 1. 沙箱分级策略

| 验证阶段 | 沙箱方案 | 说明 |
|---------|---------|------|
| **Phase A**（静态审查） | OpenClaw sandbox | sub-agent 默认运行环境，代码扫描、文件读取，不需要执行代码 |
| **Phase B**（运行时验证） | `uv venv` 隔离 | Python 虚拟环境，进程级隔离，仅 Python B/S 项目使用 |

---

## 2. 只读约束

QA Agent 对 `.staging/` 目录的访问权限（REQ-103）：

| 操作 | 权限 | 说明 |
|------|------|------|
| 读取 `.staging/src/` | ✅ 允许 | 审查源代码 |
| 读取 `.staging/tests/` | ✅ 允许 | 审查测试代码 |
| 读取 `.staging/design/` | ✅ 允许 | 审查架构设计文档 |
| 读取 `.staging/specs/` | ✅ 允许 | 审查需求文档 |
| 读取 `.staging/reviews/checklist.md` | ✅ 允许 | 读取项目级 checklist |
| **修改 `.staging/` 中的源代码文件** | ❌ **禁止** | QA 不得修改任何源代码 |
| 写入 `.staging/reviews/` | ✅ 允许 | 仅限 QA 报告输出 |
| 写入 `/tmp/`（临时目录） | ✅ 允许 | 沙盒、venv、临时文件 |

---

## 3. Phase A 沙箱（静态审查）

- sub-agent 默认在 **OpenClaw sandbox** 中运行
- 无需额外配置
- 代码扫描、lint、测试执行均在此环境中完成
- 审查对象通过文件读取（`read` 工具）获取

---

## 4. Phase B 沙箱（运行时验证）

仅 Python B/S 项目且审查级别为 S 时启用。

### 操作步骤

```bash
# 1. 创建隔离虚拟环境
uv venv /tmp/qa-venv-$$

# 2. 安装项目依赖
uv sync --project [staging_path]
# 或
uv pip install -r [staging_path]/requirements.txt

# 3. 启动服务（后台进程）
cd [staging_path] && /tmp/qa-venv-$$/bin/python [start_command] &

# 4. 执行 R1/R2 验证（见 runtime_verification_guide.md）

# 5. 验证完成后清理
```

### 临时文件管理

- 虚拟环境: `/tmp/qa-venv-{pid}/`
- 临时数据库: `/tmp/qa-test-*.db`
- 日志文件: `/tmp/qa-logs-*.log`

---

## 5. 清理流程

验证完成后**必须**执行清理（REQ-102）：

```bash
# 1. 停止后台服务进程
kill $(lsof -t -i :[port]) 2>/dev/null

# 2. 等待进程退出
sleep 2

# 3. 删除虚拟环境
rm -rf /tmp/qa-venv-*

# 4. 确认端口释放
lsof -i :[port] || echo "端口已释放"

# 5. 清理临时文件
rm -f /tmp/qa-test-*.db /tmp/qa-logs-*.log
```

---

## 6. 故障恢复

| 故障场景 | 恢复方式 |
|---------|---------|
| **进程僵尸**（服务未响应但未退出） | `kill -9 $(lsof -t -i :[port])` 强制终止 |
| **端口未释放** | 等待 30 秒后重试；或更换端口继续验证 |
| **venv 损坏** | `rm -rf /tmp/qa-venv-* && 重新创建` |
| **临时文件残留** | `rm -rf /tmp/qa-venv-* /tmp/qa-test-* /tmp/qa-logs-*` |
