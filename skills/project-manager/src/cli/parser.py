#!/usr/bin/env python3
"""CLI 参数定义（与子命令实现分离）。"""
import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="VRT Project Orchestrator v3.9.0 - 项目管理与虚拟团队编排工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 初始化项目
  pm init --repo my-project --mode standard

  # 注册子任务
  pm session-register --repo my-project --session-id "agent:analyst:subagent:123" \\
    --agent analyst-agent --phase requirement --label "编写需求文档"

  # 审批阶段
  pm approve --repo my-project --phase requirement

  # 查看状态
  pm status --repo my-project --json

更多信息请参考: docs/cli_quick_reference.md
        """
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # init - 初始化项目
    init_parser = subparsers.add_parser(
        "init", 
        help="初始化项目工作区",
        description="""
初始化项目工作区，创建必要的目录结构和状态文件。

项目模式:
  - standard: 全新项目，从零开始
  - incremental: 存量项目，在现有代码基础上开发

如果不指定 --mode，系统会自动检测目录内容并选择合适的模式。

示例:
  pm init --repo my-project --mode standard
  pm init --repo my-project --desc "智能助手项目"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    init_parser.add_argument("--repo", required=True, help="项目名称或完整路径")
    init_parser.add_argument("--desc", required=False, help="项目描述")
    init_parser.add_argument("--mode", choices=["standard", "incremental"], default=None, 
                            help="项目模式 (不指定时自动检测)")

    # scaffold - 生成锚定需求
    scaffold_parser = subparsers.add_parser(
        "scaffold", 
        help="生成锚定需求文档",
        description="""
根据原始需求文本生成带有锚点 ID 的需求文档。

每个需求会被分配唯一 ID，格式为 REQ_{FEATURE}_{序号}。

示例:
  pm scaffold --req "用户登录功能" --out specs/LOGIN_spec.md --feature LOGIN
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    scaffold_parser.add_argument("--req", required=True, help="原始需求文本")
    scaffold_parser.add_argument("--out", required=True, help="输出文件路径")
    scaffold_parser.add_argument("--feature", required=True, help="特性代码前缀 (如 LOGIN)")

    # approve - 人类专家审批
    approve_parser = subparsers.add_parser(
        "approve", 
        help="人类专家审批",
        description="""
记录人类专家对指定阶段的审批，并自动执行以下操作:
  1. 运行 ReviewEngine 自动审核产出物
  2. 审核通过后记录审批状态
  3. 自动推进到下一阶段

阶段类型:
  - discovery: 发现阶段
  - requirement: 需求阶段
  - design: 设计阶段
  - dev: 开发阶段
  - test: 测试阶段

示例:
  pm approve --repo my-project --phase requirement
  pm approve --repo my-project --phase design
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    approve_parser.add_argument("--repo", required=True, help="项目名称")
    approve_parser.add_argument("--phase", required=True, 
                               choices=["discovery", "requirement", "design", "dev", "test"],
                               help="要审批的阶段")
    approve_parser.add_argument(
        "--skip-review",
        action="store_true",
        help="跳过 ReviewEngine 自动审核（仅紧急放行；需人工已确认产出物）",
    )

    # check - 验证审批锁
    check_parser = subparsers.add_parser(
        "check", 
        help="验证审批锁状态",
        description="""
验证指定阶段是否已通过人类专家审批。

退出码:
  0 - 已审批
  1 - 未审批

示例:
  pm check --repo my-project --phase requirement
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    check_parser.add_argument("--repo", required=True, help="项目名称")
    check_parser.add_argument("--phase", required=True, 
                             choices=["discovery", "requirement", "design", "dev", "test"],
                             help="要检查的阶段")

    # audit - 需求追溯扫描
    audit_parser = subparsers.add_parser(
        "audit", 
        help="需求追溯扫描",
        description="""
验证设计文档中的需求 ID 是否完全覆盖 PRD 中的需求 ID。

扫描流程:
  1. 提取源文件（PRD）中的所有需求 ID
  2. 提取目标文件（design_manifest）中的需求 ID
  3. 计算差集，报告缺失的需求 ID

示例:
  pm audit --repo my-project \\
    --source .staging/specs/LOGIN_spec.md \\
    --target .staging/design_manifest.md
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    audit_parser.add_argument("--repo", required=True, help="项目名称")
    audit_parser.add_argument("--source", required=True, help="源文件路径（PRD）")
    audit_parser.add_argument("--target", required=True, help="目标文件路径（design_manifest）")

    # promote - 原子晋升
    promote_parser = subparsers.add_parser(
        "promote", 
        help="原子晋升到基线",
        description="""
将暂存区（.staging/）的所有产出物原子晋升到基线目录。

晋升内容包括:
  - 需求文档
  - 设计文档
  - 源代码
  - 测试报告
  - 追溯清单

示例:
  pm promote --repo my-project
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    promote_parser.add_argument("--repo", required=True, help="项目名称")
    promote_parser.add_argument(
        "--final",
        action="store_true",
        help="最终发布：执行晋升后清空 .staging（与 promote_release(..., final=True) 一致）",
    )

    # status - 项目状态
    status_parser = subparsers.add_parser(
        "status", 
        help="显示项目健康状态",
        description="""
显示项目的健康状态，包括任务统计、卡死任务和失败任务。

输出内容:
  - 总任务数、运行中、已完成、卡死、失败
  - 卡死任务列表（含空闲时间）
  - 失败任务列表（含错误信息）

示例:
  pm status --repo my-project
  pm status --repo my-project --json
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    status_parser.add_argument("--repo", required=True, help="项目名称")
    status_parser.add_argument("--json", action="store_true", help="以 JSON 格式输出")

    # review - 自动审核
    review_parser = subparsers.add_parser(
        "review", 
        help="自动审核产出物",
        description="""
使用 ReviewEngine 自动审核产出物质量。

产出物类型:
  - requirements: 需求文档
  - design: 设计文档
  - src: 源代码
  - review: 评审报告
  - test: 测试报告

示例:
  pm review --repo my-project \\
    --artifact .staging/specs/LOGIN_spec.md \\
    --type requirements
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    review_parser.add_argument("--repo", required=True, help="项目名称")
    review_parser.add_argument("--artifact", required=True, help="产出物文件路径")
    review_parser.add_argument("--type", required=True, 
                               choices=["requirements", "design", "src", "review", "test"],
                               help="产出物类型")

    # phase-advance - 阶段推进
    phase_advance_parser = subparsers.add_parser(
        "phase-advance", 
        help="推进到指定阶段",
        description="""
手动推进项目到指定阶段。

阶段顺序: discovery → requirement → architect → code → review → approve → merge

使用 --force 可以跳过阶段顺序验证，但必须提供原因说明。

示例:
  pm phase-advance --repo my-project --phase design
  pm phase-advance --repo my-project --phase test --force --reason "紧急修复"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    phase_advance_parser.add_argument("--repo", required=True, help="项目名称")
    phase_advance_parser.add_argument("--phase", required=True, help="目标阶段")
    phase_advance_parser.add_argument("--session-id", default="agent:pm:main", help="当前会话 ID")
    phase_advance_parser.add_argument("--force", action="store_true", 
                                     help="强制跳过阶段转换验证")
    phase_advance_parser.add_argument("--reason", 
                                     help="强制操作的原因（使用 --force 时必填）")

    # state-get - 获取状态
    state_get_parser = subparsers.add_parser(
        "state-get", 
        help="获取当前工作流状态",
        description="""
获取项目当前的工作流状态，包括阶段、产出物和检查点。

输出格式:
  - json: 完整 JSON 结构
  - summary: 人类可读摘要

示例:
  pm state-get --repo my-project
  pm state-get --repo my-project --format summary
  pm state-get --repo my-project --include-history
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    state_get_parser.add_argument("--repo", required=True, help="项目名称")
    state_get_parser.add_argument("--format", choices=["json", "summary"], default="json", 
                                 help="输出格式")
    state_get_parser.add_argument("--include-history", action="store_true", 
                                 help="包含完整的检查点历史")

    # state-recover - 状态恢复
    state_recover_parser = subparsers.add_parser(
        "state-recover", 
        help="恢复工作流状态",
        description="""
从检查点恢复工作流状态。

不指定 --checkpoint-id 时，显示恢复建议。

示例:
  pm state-recover --repo my-project
  pm state-recover --repo my-project --checkpoint-id cp_001
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    state_recover_parser.add_argument("--repo", required=True, help="项目名称")
    state_recover_parser.add_argument("--checkpoint-id", 
                                     help="指定恢复的检查点（可选，默认使用最新）")

    # ============================================================
    # [REQ-001] SessionMonitor CLI 命令
    # ============================================================
    
    # session-register - 注册会话
    session_register_parser = subparsers.add_parser(
        "session-register", 
        help="注册子任务会话",
        description="""
注册新的子任务会话，用于追踪子任务生命周期。

PM 在派发子任务后必须调用此命令，以启动 session 追踪。

Agent 类型:
  - analyst-agent: 分析师（BA），负责需求分析
  - architect-agent: 架构师（SA），负责系统设计
  - devops-agent: 开发/测试（Dev/QA），负责编码和测试

示例:
  pm session-register --repo my-project \\
    --session-id "agent:analyst-agent:subagent:12345" \\
    --agent "analyst-agent" \\
    --phase "requirement" \\
    --label "编写登录功能 PRD" \\
    --summary "分析用户登录需求，输出 PRD 文档"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    session_register_parser.add_argument("--repo", required=True, help="项目名称")
    session_register_parser.add_argument("--session-id", required=True, 
                                        help="OpenClaw 会话 ID，格式: agent:<type>:subagent:<id>")
    session_register_parser.add_argument("--agent", required=True, 
                                        help="Agent ID (analyst-agent, architect-agent, devops-agent)")
    session_register_parser.add_argument("--phase", required=True, 
                                        help="阶段 (requirement, architect, code, test)")
    session_register_parser.add_argument("--label", required=True, 
                                        help="任务标签（供人类识别）")
    session_register_parser.add_argument("--summary", default="", 
                                        help="任务摘要（截断至 200 字符）")
    session_register_parser.add_argument("--expected-artifacts", nargs="*", default=[], 
                                        help="预期产出物路径列表")
    session_register_parser.add_argument("--parent-id", 
                                        help="父会话 ID（用于重试链）")
    
    # session-poll - 轮询状态
    session_poll_parser = subparsers.add_parser(
        "session-poll", 
        help="轮询更新会话状态",
        description="""
轮询并更新会话状态。

状态类型:
  - RUNNING: 运行中
  - COMPLETED: 已完成
  - FAILED: 已失败

示例:
  pm session-poll --repo my-project \\
    --session-id "agent:analyst-agent:subagent:12345" \\
    --status "RUNNING" \\
    --progress "正在分析需求第 3 节"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    session_poll_parser.add_argument("--repo", required=True, help="项目名称")
    session_poll_parser.add_argument("--session-id", required=True, help="会话 ID")
    session_poll_parser.add_argument("--status", help="新状态 (RUNNING, COMPLETED, FAILED)")
    session_poll_parser.add_argument("--progress", help="进度描述")
    
    # session-complete - 标记完成
    session_complete_parser = subparsers.add_parser(
        "session-complete", 
        help="标记会话完成",
        description="""
标记会话为已完成，并记录实际产出物。

PM 在收到子代理完成汇报后必须调用此命令。

示例:
  pm session-complete --repo my-project \\
    --session-id "agent:analyst-agent:subagent:12345" \\
    --artifacts ".staging/specs/LOGIN_spec.md"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    session_complete_parser.add_argument("--repo", required=True, help="项目名称")
    session_complete_parser.add_argument("--session-id", required=True, help="会话 ID")
    session_complete_parser.add_argument("--artifacts", nargs="*", default=[], 
                                        help="实际产出物路径列表")
    
    # session-fail - 标记失败
    session_fail_parser = subparsers.add_parser(
        "session-fail", 
        help="标记会话失败",
        description="""
标记会话为失败状态，并记录错误信息。

错误类型:
  - TIMEOUT: 执行超时
  - TRUNCATED: 输出被截断
  - API_RATE_LIMIT: API 限流
  - UNKNOWN: 未知原因

示例:
  pm session-fail --repo my-project \\
    --session-id "agent:devops-agent:subagent:12345" \\
    --error "编译失败：缺少依赖" \\
    --error-type "UNKNOWN"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    session_fail_parser.add_argument("--repo", required=True, help="项目名称")
    session_fail_parser.add_argument("--session-id", required=True, help="会话 ID")
    session_fail_parser.add_argument("--error", required=True, help="错误信息")
    session_fail_parser.add_argument("--error-type", default="UNKNOWN", 
                                    help="错误类型 (TIMEOUT, TRUNCATED, API_RATE_LIMIT, UNKNOWN)")
    
    # session-detect-stuck - 检测卡死
    session_detect_stuck_parser = subparsers.add_parser(
        "session-detect-stuck", 
        help="检测卡死会话",
        description="""
检测并标记长时间无响应的会话。

默认超时阈值（按角色）:
  - analyst-agent: 10 分钟
  - architect-agent: 20 分钟
  - devops-agent: 40 分钟
  - 默认: 30 分钟

示例:
  pm session-detect-stuck --repo my-project
  pm session-detect-stuck --repo my-project --timeout 300
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    session_detect_stuck_parser.add_argument("--repo", required=True, help="项目名称")
    session_detect_stuck_parser.add_argument("--timeout", type=int, default=None, 
                                            help="超时秒数（覆盖默认阈值）")

    # ============================================================
    # [REQ-002] RetryDispatcher CLI 命令
    # ============================================================
    
    # retry-classify - 失败分类
    retry_classify_parser = subparsers.add_parser(
        "retry-classify", 
        help="失败分类",
        description="""
对失败的会话进行自动分类，判断失败原因。

失败类型:
  - TIMEOUT: 执行超时（可重试）
  - TRUNCATED: 输出被截断（可重试）
  - API_RATE_LIMIT: API 限流（可重试）
  - UNKNOWN: 未知原因（需要人工判断）

示例:
  pm retry-classify --repo my-project \\
    --session-id "agent:devops-agent:subagent:12345"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    retry_classify_parser.add_argument("--repo", required=True, help="项目名称")
    retry_classify_parser.add_argument("--session-id", required=True, help="失败的会话 ID")
    
    # retry-decide - 重试决策
    retry_decide_parser = subparsers.add_parser(
        "retry-decide", 
        help="重试决策",
        description="""
判断失败的会话是否应该重试。

决策规则:
  - retryCount < MAX_RETRIES(1) → 允许重试
  - retryCount >= MAX_RETRIES → 超限，转入人工介入

退避策略: 指数退避，backoff = 10 * 2^retryCount 秒

示例:
  pm retry-decide --repo my-project \\
    --session-id "agent:devops-agent:subagent:12345"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    retry_decide_parser.add_argument("--repo", required=True, help="项目名称")
    retry_decide_parser.add_argument("--session-id", required=True, help="失败的会话 ID")
    
    # retry-prepare - 准备重派
    retry_prepare_parser = subparsers.add_parser(
        "retry-prepare", 
        help="准备重派任务",
        description="""
准备重派任务，生成增强的任务指令。

增强内容包括:
  - 失败原因提示
  - 特别注意事项
  - 上次已完成产出
  - 原始任务描述

会自动创建新的 session 并记录重试关系。

示例:
  pm retry-prepare --repo my-project \\
    --session-id "agent:devops-agent:subagent:12345" \\
    --original-task "实现用户登录功能，包含表单验证和 API 集成"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    retry_prepare_parser.add_argument("--repo", required=True, help="项目名称")
    retry_prepare_parser.add_argument("--session-id", required=True, help="失败的会话 ID")
    retry_prepare_parser.add_argument("--original-task", required=True, help="原始任务描述")
    
    # retry-notify - 人工通知
    retry_notify_parser = subparsers.add_parser(
        "retry-notify", 
        help="生成人工介入通知",
        description="""
生成人工介入通知，当重试超限时必须调用。

通知内容包括:
  - 完整失败历史（每次尝试的时间、失败类型）
  - 可选操作：查看日志、调整指令重新派发、取消任务、跳过阶段

通知会保存到 .staging/notifications/ 目录。

示例:
  pm retry-notify --repo my-project \\
    --session-id "agent:devops-agent:subagent:12345"
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    retry_notify_parser.add_argument("--repo", required=True, help="项目名称")
    retry_notify_parser.add_argument("--session-id", required=True, 
                                    help="需要人工介入的会话 ID")
    return parser
