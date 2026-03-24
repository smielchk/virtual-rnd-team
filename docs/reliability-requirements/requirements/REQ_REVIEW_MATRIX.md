# REQ 检视矩阵：自动化覆盖 vs 人工补查

> 版本：v1.0 | 日期：2026-03-24  
> 用途：按模块做交付前对照——**左列**以当前 `skills/project-manager/tests/` 为准；**右列**为测试无法替代或易漏项，需人工勾选。

**测试基线**（随仓库更新）：`pytest tests/` 全绿（含 `test_error_codes_consistency.py` 与退出码约定）。

---

## 图例

| 符号 | 含义 |
|------|------|
| ✅ | 有对应自动化测试类/用例覆盖 |
| ⚠️ | 部分覆盖或仅间接覆盖 |
| ❌ | 无专门测试，建议人工补查 |

---

## REQ-001：SessionMonitor CLI

| 能力点 | 自动化测试（`test_session_monitor_cli.py`） | 人工补查清单 |
|--------|---------------------------------------------|--------------|
| `session-register` 正常/重复/空参数 | `TestSessionRegisterCLI`、`TestDuplicateRegister`、`TestEmptyParameter` 等 ✅ | OpenClaw 与 `session-register` 的调用顺序是否写进运维手册；`--expected-artifacts` 与真实 spawn 一致 |
| `session-poll` 更新状态 | `TestSessionPollCLI` ✅ | 长期依赖 `_update_session_field`（私有 API）：是否计划改为公开方法 |
| `session-complete` / `session-fail` | `TestSessionCompleteCLI`、`TestSessionFailCLI`、`TestNoArtifactsComplete` ✅ | 与 BA/SA 实际 session_id 命名规范是否一致 |
| `session-detect-stuck` | `TestDetectStuckCLI` ✅ | 阈值与生产环境任务时长是否匹配 |
| `status` 与 session 展示 | `TestStatusCommand` ✅ | SKILL 中 PM 调用频率是否可执行 |
| `session_registry.json` 损坏/不存在 | `TestRegistryNotExist` 等 ✅ | 备份与恢复策略（非单测范围） |
| 退出码 10/11 等 | `test_error_codes_consistency.py` `TestSessionErrorCodes` ✅ | 其他 session 分支仍可能 `exit 1`，是否与 `error_codes.md` 声明「全部域化」一致 |

---

## REQ-002：RetryDispatcher CLI

| 能力点 | 自动化测试（`test_retry_dispatcher_cli.py`） | 人工补查清单 |
|--------|---------------------------------------------|--------------|
| `retry-classify` / `retry-decide` | `TestRetryClassify`、`TestRetryDecide` ✅ | 失败类型与真实 OpenClaw 日志格式是否对齐 |
| `retry-prepare` / `retry-notify` | `TestRetryPrepare`、`TestRetryNotify` ✅ | `--auto-dispatch` 与平台 `sessions_spawn` 在目标环境是否可用 |
| 边界与异常 | `TestRetryBoundaryCases`、`TestRetryExceptionCases` ✅ | 重试次数与资源上限（防死循环）在生产配置中的值 |

---

## REQ-003：advance_phase / 工作流 CLI

| 能力点 | 自动化测试（`test_phase_workflow.py`） | 人工补查清单 |
|--------|----------------------------------------|--------------|
| `phase-advance` 正常推进 | `TestPhaseAdvanceCLI`、`TestMultipleAdvances` ✅ | 阶段名与 SKILL/PRD 用语（discovery/requirement/architect…）一致 |
| 跳过/强推/回退 | `TestSkipPhase`、`TestForceSkipPhase`、`TestRollbackPhase` ✅ | `--force` + `--reason` 审计留存（日志/合规） |
| `state-get` / `state-recover` | `TestStateGetCLI`、`TestStateRecoverCLI`、`TestRecoverNoCheckpoint` 等 ✅ | `state-recover` 若仍为「建议输出」，与 REQ 文案是否需收敛 |
| `approve` 自动推进 | `TestApproveAutoAdvance`、`TestApproveFailure` ✅ | 与 `ReviewEngine`、真实 `approve` 门禁联调（非 mock 环境） |
| 无效阶段/损坏文件 | `TestInvalidPhase`、`TestStateFileCorrupted` 等 ✅ | 退出码 31/41 与 `main.py` 全路径一致（见 REQ-005） |

---

## REQ-004：workflow_state 字段与原子写入

| 能力点 | 自动化测试（`test_workflow_state_fields.py`） | 人工补查清单 |
|--------|-----------------------------------------------|--------------|
| `current_phase` / `current_session_id` / `checkpoints` | `TestCurrentPhaseField*`、`TestCheckpointsField*` 等 ✅ | 与 `promote_release`、旧项目 `workflow_state` 混用时的兼容 |
| 并发与原子写入 | `TestConcurrentWrite`、`TestAtomicWrite` ✅ | NFS/多机挂载下 `fcntl`/`rename` 行为（需环境验证） |
| 权限/磁盘/中断等 | `TestFileWritePermissionDenied*`、`TestWriteInterrupted` 等 ✅ | 监控与告警是否接在「恢复指引」之后 |
| 数据迁移 | `TestDataMigration` ✅ | 首次上线现有项目：是否需一次性迁移脚本（非仅内存补全） |
| Checkpoint 清理 | `TestCheckpointCleanup` | 大仓库下 checkpoint 体积与保留策略 |
| 跳过用例 | 文件中 `skip` 2 处 ⚠️ | 记录原因；是否在里程碑前消除 |

---

## REQ-005：文档与错误码一致

| 能力点 | 自动化测试 | 人工补查清单 |
|--------|------------|--------------|
| `docs/error_codes.md` 存在 | `TestDocumentationConsistency.test_error_codes_md_exists` ✅ | 与 `src/utils/error_codes.py` 同步更新流程（PR checklist） |
| `docs/cli_quick_reference.md` 存在 | `test_cli_quick_reference_exists` ✅ | 与 `main.py --help` 逐项对照（命令名/参数） |
| CLI 命令 `--help` | `test_all_cli_commands_have_help` ✅ | 子命令新增时勿漏登记列表 |
| 退出码分区 | `test_error_codes_consistency.py` 多类 ✅ | **全量** `sys.exit` 是否仍大量为 `1`（见下「技术债」） |

---

## 跨 REQ / 非功能

| 项 | 说明 |
|----|------|
| **E2E 真实 OpenClaw** | 当前测试多为临时 `VRT_WORKSPACE_ROOT`；人工在目标 OpenClaw 环境跑一遍 `pm` 全流程。 |
| **性能** | `00_requirements_overview.md` §6.5 性能基线：需在约定机器上抽样验证。 |
| **安全** | 命令行参数是否含敏感 token；日志中是否脱敏。 |

---

## 技术债（建议单独 issue）

1. **`main.py` 中仍大量 `sys.exit(1)`**：若 REQ-005 要求「所有错误可机器区分」，需按模块逐条映射到 `error_codes.py`。  
2.  **`SessionMonitor._update_session_field` 私有**：建议封装公开 API 后改调用。  
3. **工作区未跟踪临时文件**：`skills/project-manager/` 下 `req004_*`、`*.backup` 等应清理或 `.gitignore`。

---

## 分次完成建议

| 批次 | 建议范围 |
|------|----------|
| 第 1 批 | REQ-001 + REQ-005 + 错误码抽样 |
| 第 2 批 | REQ-003 + REQ-004（阶段与状态文件） |
| 第 3 批 | REQ-002 + 端到端 OpenClaw |

---

_维护：每次 REQ 或测试目录变更后，更新左列「测试类名」与右列「是否仍适用」。_
