# 测试用例: Agent 可靠协作机制

> VRT Skills 工程可靠性增强 — 完整测试用例
> 
> 版本：v1.0 | 日期：2026-03-18
> 对应 PRD: `01_PRD.md`
> 对应架构: `02_architecture.md`

---

## 测试环境

- Python ≥ 3.9
- 测试框架：pytest
- 测试目录：`skills/project-manager/tests/test_reliability/`
- 数据目录：`tests/test_reliability/fixtures/`

---

## TC-001: SessionMonitor — register_session

**需求**：[REQ_RELIABILITY_002] 子任务注册与可见性
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 001-1 | 正常注册一个 session | session_id="sess_001", agent_id="analyst-agent", phase="requirement", label="PRD for LOGIN" | registry 中新增一条记录，status=SPAWNED，sessionId 匹配 |
| 001-2 | 注册时自动生成时间戳 | 不传时间参数 | spawnedAt、lastActivityAt 为 ISO8601 格式，且两者相等 |
| 001-3 | 注册时带 task_summary | task_summary="编写登录模块PRD..."(200字以上) | taskSummary 截断为前 200 字 |
| 001-4 | 注册时带 expected_artifacts | expected_artifacts=[".staging/specs/LOGIN_spec.md"] | expectedArtifacts 字段正确存储 |
| 001-5 | 注册时带 parent_id | parent_id="sess_old" | parentId 正确记录（用于重试链追踪） |
| 001-6 | 注册时带全部参数 | 所有字段均传入 | 所有字段正确写入 registry |
| 001-7 | 重复 sessionId 注册 | 同一个 sessionId 注册两次 | sessions 列表中出现两条记录（不覆盖，因为可能是不同重试） |
| 001-8 | 空 registry 文件首次注册 | registry 文件不存在 | 自动创建，schema_version="1.0"，statistics 初始化为全 0 |
| 001-9 | statistics 自动更新 | 注册 3 个 session | statistics.total=3，statistics.running=3 |

---

## TC-002: SessionMonitor — poll_and_update

**需求**：[REQ_RELIABILITY_002] 子任务注册与可见性
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 002-1 | 平台返回 completed | sessions_list 包含 sessionId="sess_001", status="completed" | registry 中该 session status 更新为 COMPLETED，completedAt 被设置 |
| 002-2 | 平台返回 failed | sessions_list 包含 status="failed", error="API限流" | status=FAILED，lastError="API限流" |
| 002-3 | 返回 SessionEvent 事件列表 | 从 RUNNING 变为 COMPLETED | 事件列表包含 1 个 COMPLETED 事件，含 sessionId/agentId/label |
| 002-4 | 多个 session 状态同时变化 | 2 个 RUNNING 变为 COMPLETED | 返回 2 个事件 |
| 002-5 | 平台无变化 | sessions_list 返回的状态与 registry 一致 | 返回空事件列表，registry 不变 |
| 002-6 | 平台返回未知的 session | sessions_list 包含 registry 中不存在的 sessionId | 忽略该 session，不报错 |
| 002-7 | 更新 lastActivityAt | sessions_list 返回 RUNNING session | lastActivityAt 更新为当前时间 |

---

## TC-003: SessionMonitor — detect_stuck_sessions

**需求**：[REQ_RELIABILITY_003] 超时检测与 STUCK 判定
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 003-1 | BA 超过 10 分钟无活动 | analyst-agent, lastActivityAt=11min前 | 标记 STUCK，failureType=TIMEOUT |
| 003-2 | BA 9 分钟无活动（未超时） | analyst-agent, lastActivityAt=9min前 | 不标记 STUCK |
| 003-3 | SA 超过 20 分钟无活动 | architect-agent, lastActivityAt=21min前 | 标记 STUCK |
| 003-4 | SA 19 分钟无活动（未超时） | architect-agent, lastActivityAt=19min前 | 不标记 STUCK |
| 003-5 | Dev 超过 40 分钟无活动 | devops-agent, lastActivityAt=41min前 | 标记 STUCK |
| 003-6 | Dev 39 分钟无活动（未超时） | devops-agent, lastActivityAt=39min前 | 不标记 STUCK |
| 003-7 | 未知角色使用默认阈值 | agent_id="unknown", lastActivityAt=31min前 | 标记 STUCK（默认30min） |
| 003-8 | 已 COMPLETED 的 session 不检测 | status=COMPLETED, lastActivityAt=很久前 | 不标记 STUCK |
| 003-9 | 已 STUCK 的 session 不重复标记 | status=STUCK, lastActivityAt=很久前 | 不重复标记 |
| 003-10 | 多个 session 同时 STUCK | 2 个 RUNNING session 均超过阈值 | 返回 2 个 STUCK 记录，statistics.stuck=2 |
| 003-11 | STUCK 时记录 idle 时长 | 35min 无活动 | lastError 包含 "35min" 字样 |

---

## TC-004: SessionMonitor — 状态变更与查询

**需求**：[REQ_RELIABILITY_002]
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 004-1 | mark_completed | session_id 存在 | status=COMPLETED，completedAt 设置，statistics 更新 |
| 004-2 | mark_completed 带 artifacts | artifacts=["LOGIN_spec.md"] | actualArtifacts 字段更新 |
| 004-3 | mark_completed 不存在的 session | session_id 不存在 | 返回 None，不报错 |
| 004-4 | mark_failed | session_id 存在, failure_type=TIMEOUT | status=FAILED，failureType=TIMEOUT |
| 004-5 | mark_failed 记录到 retryHistory | session_id 存在 | retryHistory 新增一条记录 |
| 004-6 | get_session | 存在的 session_id | 返回该 session 的完整字典 |
| 004-7 | get_session 不存在 | 不存在的 session_id | 返回 None |
| 004-8 | get_running_sessions | 3个RUNNING + 1个COMPLETED | 返回 3 条记录 |
| 004-9 | get_summary | 混合状态 | statistics 正确，stuck_sessions 和 failed_sessions 列表正确 |

---

## TC-005: SessionMonitor — 重试控制

**需求**：[REQ_RELIABILITY_006] 失败重派机制
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 005-1 | can_retry retryCount=0 | session 未重试过 | 返回 True |
| 005-2 | can_retry retryCount=1 | session 已重试 1 次 | 返回 False |
| 005-3 | record_retry | old="sess_old", new="sess_new", reason="TIMEOUT" | 旧 session retryCount=1，status=RETRYING，retryHistory 新增记录 |
| 005-4 | record_retry 不存在的 session | 不存在的 session_id | 无变化，不报错 |

---

## TC-006: OutputProbe — 通用探针

**需求**：[REQ_RELIABILITY_005] 产出完整性探针
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 006-1 | 文件不存在 | 不存在的路径 | (False, ["文件不存在"]) |
| 006-2 | 文件过短 (<200B) | 100 字节内容 | (False, [含"过短"]) |
| 006-3 | 正常文件 | 500 字节内容 | (True, []) |
| 006-4 | 未闭合代码块（奇数个 ```） | 内容含 3 个 ``` | (False, [含"未闭合"]) |
| 006-5 | 闭合代码块（偶数个 ```） | 内容含 4 个 ``` | 不因此失败 |
| 006-6 | 文件末尾有截断标记 | 末尾含 "[TRUNCATED]" | (False, [含"截断标记"]) |
| 006-7 | 文件中间有截断标记但末尾没有 | 中间含 "[TRUNCATED]" | 通用探针不检测中间标记（仅检查末尾100字符） |
| 006-8 | 末尾有"输出被截断" | 末尾含 "... [输出被截断]" | (False, [含"截断标记"]) |
| 006-9 | 未闭合列表项 | 最后一行为 "-" 无内容 | (False, [含"未完成"]) |
| 006-10 | 编码异常 | 非 UTF-8 文件 | (False, [含"读取失败"]) |

---

## TC-007: OutputProbe — PRD 专用探针

**需求**：[REQ_RELIABILITY_005]
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 007-1 | 完整 PRD | 含 [REQ_LOGIN_001] + 背景章节 + 目标章节 + 功能章节 | (True, []) |
| 007-2 | 缺少 REQ 锚点 | 无 [REQ_xxx] 标识 | (False, [含"需求锚点"]) |
| 007-3 | 缺少"背景"章节 | 有锚点但无"背景" | (False, [含"缺少核心章节: 背景"]) |
| 007-4 | 缺少"目标"章节 | 有锚点有背景但无"目标" | (False, [含"缺少核心章节: 目标"]) |
| 007-5 | 缺少"功能"章节 | 有锚点有背景有目标但无"功能" | (False, [含"缺少核心章节: 功能"]) |
| 007-6 | 通用探针失败 + PRD 探针失败 | 文件过短且无锚点 | 两类问题都返回 |
| 007-7 | 通用探针通过 + PRD 探针通过 | 完整 PRD | (True, []) |

---

## TC-008: OutputProbe — 设计文档专用探针

**需求**：[REQ_RELIABILITY_005]
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 008-1 | 完整设计文档 | 含 API 章节 | (True, []) |
| 008-2 | 缺少 API/接口章节 | 无"API"和"接口" | (False, [含"API/接口"]) |
| 008-3 | 含"接口"但不含"API" | 有"接口" | (True, [])（任一关键词即可） |
| 008-4 | 含 Mermaid 图表且闭合 | ```mermaid 正确闭合 | (True, []) |
| 008-5 | 含未闭合 Mermaid 图表 | ```mermaid 后无闭合 ``` | (False, [含"未闭合"]) |

---

## TC-009: OutputProbe — 评审报告专用探针

**需求**：[REQ_RELIABILITY_005]
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 009-1 | 含 [SA_APPROVED] | 末尾有签章 | (True, []) |
| 009-2 | 含 [SA_REJECTED] | 末尾有签章 | (True, []) |
| 009-3 | 无签章 | 无 [SA_APPROVED] 和 [SA_REJECTED] | (False, [含"签章"]) |
| 009-4 | 签章变体 [sa_approved]（小写） | 小写签章 | (False, [含"签章"]) — 必须精确匹配大写 |
| 009-5 | 通用探针失败 + 无签章 | 截断且无签章 | 两类问题都返回 |

---

## TC-010: ReviewEngine — 审核决策

**需求**：[REQ_RELIABILITY_004] 产出物自动审核
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 010-1 | 全部通过 | 所有检查项 passed | result.passed=True, recommendation=APPROVE, score=1.0 |
| 010-2 | 有阻断项失败 | PRD-01 未通过 | result.passed=False, recommendation=REWORK |
| 010-3 | 仅有非阻断项失败 | PRD-04（核心章节）未通过 | result.passed=True（无阻断失败），但有 non_blocking_warnings |
| 010-4 | score < 0.6 | 5 项中 3 项失败 | recommendation=REWORK |
| 010-5 | 连续 2 次 REWORK | 同一 session_id 连续第 2 次有阻断失败 | recommendation=ESCALATE |
| 010-6 | REWORK 后恢复 | 第 1 次 REWORK，第 2 次全通过 | recommendation=APPROVE，rework_count 重置为 0 |
| 010-7 | 不同 session 不共享计数 | session_A REWORK 1 次，session_B 首次 | session_B = REWORK（不是 ESCALATE） |
| 010-8 | 探针失败视为阻断 | probe 发现截断，checklist 全通过 | result.passed=False, blocking_failures 含探针问题 |

---

## TC-011: ReviewEngine — PRD 审核

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | artifact_type | 检查项 | 预期 |
|---|------|--------------|--------|------|
| 011-1 | requirements | 完整 PRD | PRD-01~06 全通过 | APPROVE |
| 011-2 | requirements | 无 REQ 锚点 | PRD-01 阻断 | REWORK |
| 011-3 | requirements | 无验收标准 | PRD-03 阻断 | REWORK |
| 011-4 | requirements | 文件末尾截断 | PRD-06 阻断 + 探针失败 | REWORK |
| 011-5 | requirements | 无中文（全英文） | PRD-05 非阻断 | APPROVE（有警告） |
| 011-6 | requirements | 文件不存在 | PRD-01 阻断 | REWORK |

---

## TC-012: ReviewEngine — 设计文档审核

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | artifact_type | 检查项 | 预期 |
|---|------|--------------|--------|------|
| 012-1 | design | 完整设计 | DES-01~06 全通过 | APPROVE |
| 012-2 | design | 未引用 PRD ID | DES-02 阻断 | REWORK |
| 012-3 | design | 无接口定义 | DES-04 阻断 | REWORK |
| 012-4 | design | 增量模式缺少 design_manifest | DES-05 阻断 | REWORK |
| 012-5 | design | 无 Mermaid 图 | DES-03 非阻断 | APPROVE（有警告） |

---

## TC-013: ReviewEngine — 代码审核

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | artifact_type | 检查项 | 预期 |
|---|------|--------------|--------|------|
| 013-1 | src | 完整代码 | SRC-01~05 全通过 | APPROVE |
| 013-2 | src | 无 traceability_manifest | SRC-02 阻断 | REWORK |
| 013-3 | src | 含硬编码密钥 | SRC-05 阻断 | REWORK |
| 013-4 | src | 无测试文件 | SRC-04 非阻断 | APPROVE（有警告） |

---

## TC-014: ReviewEngine — 评审报告审核

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | artifact_type | 检查项 | 预期 |
|---|------|--------------|--------|------|
| 014-1 | review | 含 [SA_APPROVED] | CR-01~03 全通过 | APPROVE |
| 014-2 | review | 含 [SA_REJECTED] 且有修复建议 | CR-01~03 全通过 | APPROVE |
| 014-3 | review | [SA_REJECTED] 但无修复建议 | CR-03 阻断 | REWORK |
| 014-4 | review | 无签章 | CR-02 阻断 | REWORK |
| 014-5 | review | 文件不存在 | CR-01 阻断 | REWORK |

---

## TC-015: ReviewEngine — 测试报告审核

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | artifact_type | 检查项 | 预期 |
|---|------|--------------|--------|------|
| 015-1 | test | 含 PASS 总结 + 回归结果 | QA-01~04 全通过 | APPROVE |
| 015-2 | test | 含 FAIL 总结 | QA-01 通过 | APPROVE |
| 015-3 | test | 无 PASS/FAIL 总结 | QA-02 阻断 | REWORK |
| 015-4 | test | 无回归测试结果 | QA-04 阻断 | REWORK |
| 015-5 | test | 无覆盖率数据 | QA-03 非阻断 | APPROVE（有警告） |

---

## TC-016: RetryDispatcher — 失败分类

**需求**：[REQ_RELIABILITY_006]
**优先级**：P1

| # | 用例 | 输入 | 预期 failureType |
|---|------|------|-----------------|
| 016-1 | 输出为空 | output="" | TIMEOUT |
| 016-2 | 输出含 "rate limit" | output="Error: rate limit exceeded" | API_RATE_LIMIT |
| 016-3 | 输出含 "429" | output="HTTP 429 Too Many Requests" | API_RATE_LIMIT |
| 016-4 | 输出含 "too many requests" | output="too many requests" | API_RATE_LIMIT |
| 016-5 | 输出末尾有截断标记 | output="... [输出被截断]" | TRUNCATED |
| 016-6 | 输出未闭合代码块 | output含 3 个 ``` | TRUNCATED |
| 016-7 | 输出过短 | output="OK"（2字节） | TRUNCATED |
| 016-8 | 输出正常但 session 已有 failureType | session.failureType=TIMEOUT | TIMEOUT（优先使用已有） |
| 016-9 | 未知原因 | output="Something went wrong" | TIMEOUT（默认） |

---

## TC-017: RetryDispatcher — 重派决策

**需求**：[REQ_RELIABILITY_006]
**优先级**：P1

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 017-1 | 首次失败，可以重试 | retryCount=0 | should_retry=True, backoff=60s |
| 017-2 | 已重试 1 次，不可再试 | retryCount=1 | should_retry=False |
| 017-3 | TRUNCATED 类型重派指令 | failureType=TRUNCATED | enhanced_task 含"请确保输出完整" |
| 017-4 | API_RATE_LIMIT 类型重派 | failureType=API_RATE_LIMIT | backoff=60s（当前只重试1次，统一退避） |
| 017-5 | 重派指令包含原始任务 | 任何 failureType | enhanced_task 末尾包含原始 task 内容 |
| 017-6 | 重派指令包含失败原因 | 任何 failureType | enhanced_task 含上次 failureType |
| 017-7 | 人工通知包含失败历史 | 2 次失败 | 通知含 2 条失败记录 |
| 017-8 | 人工通知包含可选操作 | 重试超限 | 通知含"跳过/修改指令/取消/查看日志"选项 |

---

## TC-018: CLI — openclaw pm status

**需求**：[REQ_RELIABILITY_002]
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 018-1 | 项目不存在 | --repo notexist | exit code ≠ 0，错误信息 |
| 018-2 | 无子任务 | 新项目无 session | 显示"总任务: 0"，exit 0 |
| 018-3 | 正常状态 | 2 running, 1 completed | 统计正确显示，exit 0 |
| 018-4 | 有卡死任务 | 1 stuck | 统计 + stuck 详情列表，exit 0 |
| 018-5 | 有失败任务 | 1 failed | 统计 + failed 详情列表，exit 0 |
| 018-6 | --json 输出 | 正常状态 | 输出合法 JSON，exit 0 |
| 018-7 | 无 --json 默认输出 | 正常状态 | 输出人类可读格式 |

---

## TC-019: CLI — openclaw pm review

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 019-1 | 审核通过 | 完整 PRD, --type requirements | exit 0，输出 "PASSED" + score |
| 019-2 | 审核不通过（阻断） | 不完整 PRD, --type requirements | exit 1，输出 "FAILED" + 阻断项列表 |
| 019-3 | 审核通过但有警告 | PRD 缺非阻断项 | exit 0，输出 warnings |
| 019-4 | 文件不存在 | --artifact 不存在的路径 | exit 1，错误信息 |
| 019-5 | 未知 type | --type unknown | exit 1 或使用通用探针 |

---

## TC-020: CLI — openclaw pm approve（内嵌审核）

**需求**：[REQ_RELIABILITY_004]
**优先级**：P0

| # | 用例 | 输入 | 预期结果 |
|---|------|------|---------|
| 020-1 | 审核通过 + approve | 完整产出物, --phase requirement | exit 0，approve 正常执行 |
| 020-2 | 审核不通过 → 拒绝 approve | 不完整产出物 | exit 1，输出审核失败项，approve **不执行** |
| 020-3 | 审核通过但人工未批准 | approve 逻辑本身需要 human approval | 按 workflow.py 现有逻辑处理（本测试关注审核层） |
| 020-4 | 前置阶段未完成 | --phase design 但 requirement 未 approve | exit 1（防跳步，Iter-5） |

---

## TC-021: workflow_state.json — 扩展字段

**需求**：[REQ_RELIABILITY_001] PM 状态恢复机制
**优先级**：P0

| # | 用例 | 操作 | 预期结果 |
|---|------|------|---------|
| 021-1 | 写入 current_phase | phase="requirement" | current_phase 字段正确存储 |
| 021-2 | 写入 current_session_id | session_id="sess_001" | current_session_id 正确存储 |
| 021-3 | 写入 checkpoint | phase 完成时写入 | checkpoint 包含 phase/status/approvedAt/artifacts/sessionId |
| 021-4 | 多个 checkpoint 按顺序 | requirement → design 完成 | checkpoints 数组有 2 条，顺序正确 |
| 021-5 | 读取状态恢复 | 读取含 checkpoint 的 state 文件 | 能正确解析 current_phase 和最新 checkpoint |

---

## TC-022: 属性测试（不变量）

**优先级**：P0

| # | 不变量 | 验证方式 |
|---|--------|---------|
| 022-1 | retry_count 永远 ≤ MAX_RETRIES (1) | 对 register + record_retry 做多次操作后验证 |
| 022-2 | 同一 sessionId 可出现多次（重试场景） | 注册同一 sessionId 2 次，registry 中有 2 条 |
| 022-3 | ReviewResult.score 始终在 [0.0, 1.0] | 对各种输入验证 score 范围 |
| 022-4 | statistics 与 sessions 列表一致 | 随机增删 session 后验证 statistics |
| 022-5 | session_registry.json 为合法 JSON | 每次写操作后 json.load() 不报错 |
| 022-6 | CLI exit code 与 ReviewResult.passed 一致 | review 命令验证 exit 0 ↔ passed=True |

---

## 用例统计

| 模块 | 用例数 | P0 | P1 |
|------|--------|----|----|
| SessionMonitor | 31 (TC-001~005) | 20 | 11 |
| OutputProbe | 22 (TC-006~009) | 0 | 22 |
| ReviewEngine | 30 (TC-010~015) | 30 | 0 |
| RetryDispatcher | 15 (TC-016~017) | 0 | 15 |
| CLI | 12 (TC-018~020) | 12 | 0 |
| workflow_state | 5 (TC-021) | 5 | 0 |
| 属性测试 | 6 (TC-022) | 6 | 0 |
| **总计** | **121** | **73** | **48** |

---

_版本: v1.0 | 作者: 天清 🐘 | 日期: 2026-03-18_
