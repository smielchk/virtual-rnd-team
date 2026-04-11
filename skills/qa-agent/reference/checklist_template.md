# QA Checklist 模板

> **来源**: PRD §4.2（4 核心维度）、§4.5（运行时维度 R1/R2）
> **用途**: SA 在 baseline 阶段从此模板选择适用项，生成项目级 checklist
> **输出路径**: `.staging/reviews/checklist.md`

---

## 使用说明

1. SA 在 baseline 阶段根据项目特点从此模板选择适用的检查项
2. 可增减检查项，但不得移除 MUST 项（除非有 PM 批准的例外声明）
3. 项目级 checklist 输出到 `.staging/reviews/checklist.md`
4. QA Agent 按项目级 checklist 逐项审查，每项必须填写 PASS/FAIL/WARN

---

## 维度 1：功能正确性（Functional Correctness）— 来源: REQ-010

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| F1 | 每个 User Story 至少有 1 个正向测试用例通过 | MUST | CE | PRD User Story 数 ≤ 通过的测试数 | test_plan.md + 测试输出 |
| F2 | 每个 User Story 至少有 1 个反向/边界测试用例通过 | MUST | CE | 边界用例覆盖 | test_plan.md + 测试输出 |
| F3 | API 接口与 architecture.md 中的 spec 一致（请求/响应格式匹配） | MUST | CE | 接口定义与实现一致 | architecture.md + 代码 diff |
| F4 | 数据模型与 DB schema/migration 一致（字段类型、约束匹配） | MUST | CE | Schema 与 ORM 定义一致 | migration 文件 + 代码 |
| F5 | 状态转换逻辑正确（如有状态机，状态图与实现匹配） | SHOULD | CE | 状态转换覆盖完整 | architecture.md + 代码逻辑 |
| F6 | 默认值、初始化、空值处理符合 PRD 要求 | MUST | SP | 无未初始化访问 | 代码扫描 |
| F7 | 测试因正确原因失败/通过（TDD 验证） | MUST | SP | 失败原因 = 功能缺失，非拼写错误 | 测试日志 |
| F8 | 错误提示信息对用户友好且有指导意义 | SHOULD | CE | 错误消息非裸 Exception | 代码审查 |

## 维度 2：代码质量（Code Quality）— 来源: REQ-010

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| Q1 | 单函数不超过 50 行（可按项目调整阈值） | SHOULD | CE | 行数统计 | 代码扫描 |
| Q2 | 无重复代码（DRY），相似逻辑已抽象 | SHOULD | SP | 无 >10 行的重复片段 | 代码扫描 |
| Q3 | 命名规范：变量/函数/类名有意义且一致 | MUST | CE | 无 `tmp1`、`data2` 等 | 代码审查 |
| Q4 | 错误处理：外部调用有 try-catch/Result 类型 | MUST | CE | 无裸 panic/unwrap | 代码扫描 |
| Q5 | 日志规范：关键路径有日志，无 DEBUG 级别泄漏到生产 | MUST | HE | 日志级别合理 | 代码扫描 |
| Q6 | 无硬编码的敏感信息（密码、密钥、URL） | MUST | CE | grep 敏感模式 | 代码扫描 |
| Q7 | 导入管理：无未使用的 import | SHOULD | CE | lint 通过 | lint 输出 |
| Q8 | 写了最小代码使测试通过（YAGNI） | MUST | SP | 无超出需求的功能 | 代码 vs PRD 对比 |
| Q9 | 输出干净：无错误、无警告 | MUST | SP | 构建输出无 warning | 构建日志 |

## 维度 3：安全性（Security）— 来源: REQ-010

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| S1 | 无 SQL 注入风险（使用参数化查询） | MUST | CE | 无字符串拼接 SQL | 代码扫描 |
| S2 | 无 XSS 风险（输入转义/消毒） | MUST | CE | 用户输入有处理 | 代码扫描 |
| S3 | 无路径遍历风险（路径拼接有校验） | MUST | CE | 文件操作路径有 sanitize | 代码扫描 |
| S4 | 认证/授权检查在 API 层而非仅前端 | MUST | CE+HE | 后端有 auth middleware | 代码审查 |
| S5 | 敏感数据不记录到日志 | MUST | HE | 无密码/token 明文日志 | 代码扫描 |
| S6 | 依赖无已知高危 CVE | SHOULD | HE | 依赖审计通过 | `npm audit` / `pip audit` |
| S7 | 环境变量用于配置，无硬编码凭证 | MUST | CE | `.env` 引用 | 代码扫描 |
| S8 | 使用了安全的 HTTP 头（CORS、CSP 等） | SHOULD | HE | 安全头配置正确 | 代码/配置审查 |
| S9 | 密码/凭证使用安全哈希存储（bcrypt 等） | MUST | CE+HE | 非明文存储 | 代码审查 |

## 维度 4：架构合规（Architecture Compliance）— 来源: REQ-010

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| A1 | 目录结构与 architecture.md 定义的模块划分一致 | MUST | CE | 文件位置匹配 | 目录树 vs 架构图 |
| A2 | 模块间依赖方向正确（无循环依赖） | MUST | CE | 依赖图无环 | import 分析 |
| A3 | 新增的 API endpoint 在 architecture.md 中有定义 | MUST | CE | 无未规划的 API | diff vs spec |
| A4 | 数据流向与架构设计一致 | SHOULD | CE | 调用链匹配 | 代码跟踪 |
| A5 | 配置管理方式与架构设计一致 | SHOULD | CE | 配置文件格式/位置 | 代码扫描 |
| A6 | 技术选型未超出 architecture.md 规定的范围 | MUST | CE | 无引入新框架/库 | 依赖 diff |
| A7 | 不变量和契约在代码中有体现 | SHOULD | HE | 核心不变量被代码保证 | 代码 vs architecture.md |

## 维度 5：运行时验证（R1）— 仅 Python B/S — 来源: REQ-050, REQ-052

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| R1.1 | 服务能正常启动，无启动报错 | MUST | HE | 进程存活 + 端口监听 | `exec` 启动 + 端口检查 |
| R1.2 | 核心 API 端点返回预期状态码（200/201） | MUST | HE | HTTP 响应码匹配 | HTTP 请求 |
| R1.3 | 核心 API 端点返回正确数据格式（JSON schema 匹配） | MUST | HE | 响应体结构正确 | 响应体校验 |
| R1.4 | 前端页面可访问且渲染正常（无白屏） | SHOULD | HE | 页面加载完成 | browser 工具截图 |
| R1.5 | 前端核心交互路径可用（按钮点击、表单提交等） | SHOULD | HE | 操作后状态变化正确 | browser 工具交互 + 截图对比 |
| R1.6 | 错误页面正常展示（404、500 等，非白屏） | SHOULD | HE | 有错误提示内容 | 请求不存在路由 |
| R1.7 | 数据库连接正常，CRUD 操作完整 | MUST | HE | 增删改查均通过 | API 请求序列 |

## 维度 6：日志/指标验证（R2）— 仅 Python B/S — 来源: REQ-050, REQ-053

| # | 检查项 | MUST/SHOULD | 来源 | 判定依据 | 证据来源 |
|---|--------|-------------|------|---------|---------|
| R2.1 | 启动后 30 秒内无 ERROR 级别日志 | MUST | HE | 日志过滤 ERROR=0 | `exec` 读日志 |
| R2.2 | 无未处理的异常堆栈（无 traceback） | MUST | HE | 无 traceback 输出 | 日志扫描 |
| R2.3 | 核心请求的响应延迟 < PRD 阈值（如有定义） | SHOULD | HE | P99 < 阈值 | HTTP 计时 |
| R2.4 | 无内存泄漏信号（连续请求后内存不持续增长） | SHOULD | HE | 内存曲线平稳 | 监控工具（可选） |

---

## Checklist 使用规则

| 规则 | 说明 | 来源 REQ |
|------|------|---------|
| **每项必须有结论** | PASS / FAIL / WARN 三选一，不允许跳过 | REQ-013 |
| **结论必须附带证据** | 文件:行号 / 测试用例名 / 工具输出 | REQ-014 |
| **缺项 = 报告不完整** | 未填写的检查项导致报告不完整，PM 不得放行 | REQ-015 |
| **MUST FAIL = 阻断** | MUST 项 FAIL 时，Code Agent 必须修复才能继续 | REQ-016 |
| **SHOULD FAIL = PM 裁定** | SHOULD 项 FAIL 时，由 PM 决定是否放行或要求修复 | REQ-016 |
| **TDD 例外声明** | 支持例外（如抛弃型原型），需 PM 批准并在 checklist 中标注 | REQ-044 |
