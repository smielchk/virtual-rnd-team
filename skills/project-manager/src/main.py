#!/usr/bin/env python3
import json
import logging
import os
import argparse
import sys
import subprocess
import datetime
import dotenv
from pathlib import Path

# Determine paths
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)

# Load env from parent directory (project-manager)
env_path = os.path.join(parent_dir, '.env')
dotenv.load_dotenv(env_path)

# Add parent directory to sys.path
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Import VRT Core Modules (Unified Hub)
from src.core.workflow import WorkflowManager
from src.core.audit import AuditEngine
from src.core.intelligence import IntelligenceEngine
from src.core.healer import SelfHealer
from src.connectors.github import GitHubConnector
from src.connectors.gitcode import GitCodeConnector
from src.core.session_monitor import SessionMonitor, FailureType
from src.core.review_engine import ReviewEngine
from src.core.retry_dispatcher import RetryDispatcher
# [REQ-005] 错误码常量
from src.utils.error_codes import (
    SUCCESS, ERR_PARAM_INVALID, ERR_RESOURCE_NOT_FOUND, ERR_INTERNAL,
    ERR_SESSION_EXISTS, ERR_SESSION_NOT_FOUND, ERR_SESSION_INVALID_STATE,
    ERR_RETRY_LIMIT, ERR_RETRY_NOT_ALLOWED, ERR_RETRY_PREPARE_FAILED, ERR_RETRY_NOTIFY_FAILED,
    ERR_PHASE_INVALID_TRANSITION, ERR_PHASE_NOT_FOUND, ERR_PHASE_ROLLBACK, ERR_PHASE_SKIP,
    ERR_PHASE_RECOVER_FAILED, ERR_PHASE_APPROVE_FAILED,
    ERR_STATE_NOT_FOUND, ERR_STATE_CORRUPTED, ERR_STATE_DISK_FULL, ERR_STATE_PERMISSION, ERR_STATE_CONFLICT
)

def _exit_phase_value_error(err: ValueError) -> None:
    """Map advance_phase ValueError messages to REQ-005 exit codes."""
    msg = str(err)
    if "无效的阶段名称" in msg:
        sys.exit(ERR_PHASE_NOT_FOUND)
    if "不允许回退" in msg:
        sys.exit(ERR_PHASE_ROLLBACK)
    if "不允许跳过" in msg:
        sys.exit(ERR_PHASE_SKIP)
    sys.exit(ERR_PHASE_INVALID_TRANSITION)

# Setup Logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

def load_config(path):
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    return {}

def main():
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

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    # Load Base Configuration
    config_path = os.path.join(parent_dir, "data", "config.json")
    config = load_config(config_path)
    sc_config = config.get("source_control", {})
    
    # [DECOUPLING] Prioritize Env
    provider = os.getenv("VRT_SC_PROVIDER", sc_config.get("provider", "github"))
    namespace = os.getenv("VRT_SC_NAMESPACE", sc_config.get("namespace"))
    
    # Initialize Core Hub (If repo is provided)
    if hasattr(args, 'repo') and args.repo:
        repo_id = args.repo.split('/')[-1]
        
        # [FIX] For status command, check if project exists before initializing WorkflowManager
        # (which auto-creates directories)
        if args.command == "status":
            vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
            # Check both with and without "projects" subdirectory to match WorkflowManager behavior
            project_dir_with_projects = Path(vrt_root) / "projects" / repo_id
            project_dir_without_projects = Path(vrt_root) / repo_id
            
            # Project exists if either structure has a .staging directory
            has_staging = ((project_dir_with_projects / ".staging").exists() or 
                          (project_dir_without_projects / ".staging").exists())
            
            if not has_staging:
                logger.error(f"❌ Project '{args.repo}' not initialized")
                sys.exit(ERR_RESOURCE_NOT_FOUND)  # REQ-005: 2
        
        wf = WorkflowManager(project_id=repo_id, logger=logger)
    else:
        wf = None
    
    # Commands that don't require repo
    if args.command == "scaffold":
        engine = IntelligenceEngine(logger=logger, config_path=config_path)
        tasks = engine.analyze_requirement(args.req)
        if not tasks:
            sys.exit(ERR_PARAM_INVALID)
        
        feature_code = args.feature.strip().upper()
        with open(args.out, "w") as f:
            f.write(f"# Requirements: {args.req}\nStatus: PENDING_APPROVAL\n\n")
            for i, task in enumerate(tasks):
                req_id = f"REQ_{feature_code}_{i+1:03}"
                f.write(f"## [{req_id}] {task.get('title')}\n{task.get('body')}\n\n")
        logger.info(f"✅ Scaffolded: {args.out} with feature namespace [{feature_code}]")
        return
    
    if args.command == "init":
        # Determine Path
        full_repo_path = f"{namespace}/{repo_id}" if namespace and '/' not in args.repo else args.repo
        logger.info(f"🚀 Initializing VRT Project: {full_repo_path} (Mode: {args.mode})...")
        
        # 1. Physical Healing
        healer = SelfHealer(wf.project_workspace_root)
        healer.heal()
        
        # [V3.6.4-GIT] Create .gitignore to filter staging and sidecars
        gitignore_path = wf.project_workspace_root / ".gitignore"
        if not gitignore_path.exists():
            with open(gitignore_path, "w") as f:
                f.write(".staging/\n.env\n__pycache__/\n*.pyc\nvenv/\n.venv/\n*.log\n*.sha256\n")
            logger.info("✅ Created .gitignore with Hardened filters.")
        
        # 2. Set Mode (Only if explicitly provided, otherwise rely on WorkflowManager's auto-detect)
        if args.mode:
            wf.set_project_mode(args.mode)
        
        # 3. Remote Repo Creation
        try:
            if provider == "gitcode":
                connector = GitCodeConnector(logger=logger)
                connector.create_repo(full_repo_path, description=args.desc)
            else:
                subprocess.run(["gh", "repo", "create", full_repo_path, "--private", "--add-readme"], check=False)
            logger.info(f"✅ Remote repository ready: {full_repo_path}")
        except Exception as e:
            logger.warning(f"Repo creation skipped/failed: {e}")

    elif args.command == "approve":
        # [Step 4] Pre-approval review gate
        wf.logger.info(f"✍️ Recording Human Approval for {args.phase}...")
        
        # Phase to artifact mapping (dirs are relative to .staging/, aligned with promote_release)
        phase_artifact_map = {
            "requirement": {
                "patterns": ["*_spec.md"],
                "dir": "specs",
                "type": "requirements"
            },
            "design": {
                "patterns": ["*_design.md"],
                "dir": "design",
                "type": "design"
            },
            "dev": {
                "patterns": ["traceability_manifest.md", "traceability_manifest.json"],
                "dir": "src",
                "type": "src"
            },
            "test": {
                "patterns": ["*_report.md", "*_test_report.md", "test_report.md"],
                "dir": "tests",
                "type": "test"
            },
            "discovery": {
                "patterns": ["*.md"],
                "dir": "reviews",
                "type": "review"
            }
        }
        
        # Find artifacts for this phase
        phase_config = phase_artifact_map.get(args.phase)
        all_passed = True
        
        if phase_config:
            staging_dir = wf.project_staging_dir
            artifact_dir = staging_dir / phase_config["dir"]
            
            artifacts_to_review = []
            seen_resolved = set()
            
            def _add_review_path(candidate: Path) -> None:
                if not candidate.exists():
                    return
                try:
                    key = candidate.resolve()
                except OSError:
                    return
                if key in seen_resolved:
                    return
                seen_resolved.add(key)
                artifacts_to_review.append(candidate)
            
            # 1) Physical staging first (canonical: promote_release uses .staging/<dir>/, not workflow_state)
            if artifact_dir.exists():
                for pattern in phase_config["patterns"]:
                    for p in artifact_dir.glob(pattern):
                        _add_review_path(p)
            if not artifacts_to_review:
                for pattern in phase_config["patterns"]:
                    for p in staging_dir.glob(pattern):
                        _add_review_path(p)
            
            # 2) workflow_state.json (legacy submit_artifact / approve_artifact paths)
            if "artifacts" in wf.state:
                for artifact_name, artifact_info in wf.state["artifacts"].items():
                    artifact_type = artifact_info.get("type", "")
                    if (artifact_type == phase_config["type"] or
                            (phase_config["type"] == "requirements" and artifact_type in ["requirements", "spec"])):
                        artifact_path = Path(artifact_info.get("staging_path", ""))
                        if artifact_path.exists():
                            _add_review_path(artifact_path)
                        else:
                            alt_path = staging_dir / artifact_name
                            if alt_path.exists():
                                _add_review_path(alt_path)
            
            # Review each artifact
            if artifacts_to_review:
                for artifact_path in artifacts_to_review:
                    if not artifact_path.exists():
                        continue
                        
                    result = wf.review_engine.run_review(
                        artifact_path=str(artifact_path),
                        artifact_type=phase_config["type"],
                        session_id="manual"
                    )
                    
                    if not result.passed:
                        logger.error(f"🚨 Review FAILED [{phase_config['type']}] for {artifact_path.name}")
                        logger.error(f"   Score: {result.score:.2f}")
                        for failure in result.blocking_failures:
                            logger.error(f"   - {failure}")
                        all_passed = False
                    else:
                        logger.info(f"✅ Review PASSED [{phase_config['type']}] for {artifact_path.name} - score: {result.score:.2f}")
                        if result.non_blocking_warnings:
                            for warning in result.non_blocking_warnings:
                                logger.warning(f"   ⚠️  {warning}")
            else:
                # No artifacts found for this phase
                logger.error(f"❌ No artifacts found for phase '{args.phase}', approval blocked")
                all_passed = False
        
        if not all_passed:
            logger.error(f"❌ Approval blocked: Review failures detected")
            sys.exit(ERR_PHASE_APPROVE_FAILED)  # REQ-005: 35
        
        # Original approval logic (if review passed)
        history_path = wf.approval_history_file
        history = []
        if history_path.exists():
            with open(history_path, "r") as f: history = json.load(f)
        
        history.append({
            "phase": args.phase, "approver": "Human Expert",
            "timestamp": datetime.datetime.utcnow().isoformat(), "status": "APPROVED"
        })
        with open(history_path, "w") as f: json.dump(history, f, indent=2)
        logger.info(f"✅ UNLOCKED: {args.phase}")
        
        # [REQ-003] 新增：审核通过后自动推进阶段
        try:
            next_phase = _get_next_phase(args.phase)
            if not next_phase:
                logger.info(f"ℹ️  {args.phase} 是最后一个阶段，无需推进")
            else:
                current_session_id = _get_current_session_id()
                advance_result = wf.advance_phase(
                    new_phase=next_phase,
                    session_id=current_session_id
                )
                logger.info(f"✅ 阶段已自动推进: {args.phase} → {next_phase}")
                print(json.dumps(advance_result, indent=2, ensure_ascii=False))
        except Exception as e:
            logger.warning(f"⚠️  自动推进阶段失败（但不影响审核）: {e}")

    elif args.command == "check":
        passed, msg = wf.check_human_approval(args.phase)
        if passed:
            logger.info(f"✅ GATE OPEN: {msg}")
            sys.exit(0)
        else:
            logger.error(f"❌ GATE CLOSED: {msg}")
            sys.exit(1)

    elif args.command == "audit":
        auditor = AuditEngine(logger=logger)
        success, _ = auditor.verify_traceability(args.source, args.target)
        if not success:
            sys.exit(ERR_INTERNAL)

    elif args.command == "promote":
        logger.info("📦 Commencing Atomic Promotion...")
        release_ver = f"v{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        success, msg = wf.promote_release(release_version=release_ver)
        if success:
            logger.info(f"✅ PROMOTED: {msg}")
        else:
            logger.error(f"❌ PROMOTION FAILED: {msg}")
            sys.exit(ERR_INTERNAL)

    elif args.command == "status":
        # Show project health status
        try:
            summary = wf.session_monitor.get_summary()
            stats = summary.get("statistics", {})
            
            if args.json:
                # JSON output
                output = {
                    "project": args.repo,
                    "statistics": stats,
                    "stuck_sessions": summary.get("stuck_sessions", []),
                    "failed_sessions": summary.get("failed_sessions", [])
                }
                print(json.dumps(output, indent=2, ensure_ascii=False))
            else:
                # Human-readable output
                logger.info(f"📊 项目健康状态: {args.repo}")
                logger.info(f"   总任务: {stats.get('total', 0)}    "
                           f"运行中: {stats.get('running', 0)}    "
                           f"已完成: {stats.get('completed', 0)}    "
                           f"卡死: {stats.get('stuck', 0)}    "
                           f"失败: {stats.get('failed', 0)}")
                
                # Show stuck sessions
                stuck = summary.get("stuck_sessions", [])
                if stuck:
                    logger.warning(f"⚠️ 卡死任务:")
                    for sess in stuck:
                        idle_min = 0
                        if "lastActivityAt" in sess and sess["lastActivityAt"]:
                            try:
                                ts = sess["lastActivityAt"]
                                if ts.endswith("Z"):
                                    ts = ts[:-1] + "+00:00"
                                last = datetime.datetime.fromisoformat(ts)
                                now = datetime.datetime.now(datetime.timezone.utc)
                                if last.tzinfo is None:
                                    last = last.replace(tzinfo=datetime.timezone.utc)
                                idle_min = int((now - last).total_seconds() / 60)
                            except (ValueError, TypeError):
                                idle_min = -1
                        idle_str = f"{idle_min}min" if idle_min >= 0 else "unknown"
                        logger.warning(f"   - [{sess.get('agentId', 'unknown')}] {sess.get('label', 'unknown')} "
                                      f"(idle={idle_str})")
                
                # Show failed sessions
                failed = summary.get("failed_sessions", [])
                if failed:
                    logger.error(f"❌ 失败任务:")
                    for sess in failed:
                        logger.error(f"   - {sess.get('label', 'unknown')}: {sess.get('lastError', 'unknown')}")
            
            sys.exit(0)
        except Exception as e:
            logger.error(f"❌ Failed to get status: {e}")
            sys.exit(ERR_INTERNAL)

    elif args.command == "review":
        # Auto-review artifact
        artifact_path = Path(args.artifact)
        
        if not artifact_path.exists():
            logger.error(f"❌ Artifact not found: {artifact_path}")
            sys.exit(ERR_RESOURCE_NOT_FOUND)
        
        try:
            result = wf.review_engine.run_review(
                artifact_path=str(artifact_path),
                artifact_type=args.type,
                session_id="manual"
            )
            
            if result.passed:
                logger.info(f"✅ Review PASSED [{args.type}] - score: {result.score:.2f}")
                if result.non_blocking_warnings:
                    logger.warning("⚠️ Warnings:")
                    for warning in result.non_blocking_warnings:
                        logger.warning(f"   - {warning}")
                sys.exit(0)
            else:
                logger.error(f"🚨 Review FAILED [{args.type}] - score: {result.score:.2f}")
                logger.error("Blocking Failures:")
                for failure in result.blocking_failures:
                    logger.error(f"   - {failure}")
                sys.exit(ERR_PHASE_APPROVE_FAILED)
        except Exception as e:
            logger.error(f"❌ Review failed: {e}")
            sys.exit(ERR_INTERNAL)

    # ============================================================
    # [REQ-003] 新增命令处理
    # ============================================================
    
    elif args.command == "phase-advance":
        """手动推进阶段"""
        try:
            # 验证 --force 参数需要 --reason
            if args.force and not args.reason:
                logger.error("❌ --force 参数需要 --reason 说明")
                sys.exit(ERR_PARAM_INVALID)
            
            # [REQ-003] 调用 advance_phase，传递 --force 和 --reason 参数
            advance_result = wf.advance_phase(
                new_phase=args.phase,
                session_id=args.session_id,
                force=args.force,
                force_reason=args.reason
            )
            
            logger.info(f"✅ 阶段已推进: {advance_result.get('current_phase', args.phase)}")
            print(json.dumps(advance_result, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except ValueError as e:
            logger.error(f"❌ {e}")
            _exit_phase_value_error(e)
        except Exception as e:
            logger.error(f"❌ 阶段推进失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "state-get":
        """获取当前工作流状态"""
        try:
            # [REQ-003] 在 CLI 层验证 JSON 文件有效性
            state_file_path = wf.state_file
            if state_file_path.exists():
                try:
                    with open(state_file_path, 'r') as f:
                        json.load(f)  # 验证 JSON 格式
                except json.JSONDecodeError as e:
                    logger.error(f"❌ workflow_state.json 损坏: {e}")
                    logger.info("💡 提示: 请手动修复文件或重新初始化项目")
                    sys.exit(ERR_STATE_CORRUPTED)
            
            # 获取当前状态
            state = wf.get_current_state()
            
            if args.format == "json":
                # 输出完整 JSON
                output = state
                if not args.include_history and "checkpoints" in state:
                    output = state.copy()
                    output["checkpoints_summary"] = f"{len(state['checkpoints'])} 个检查点"
                    del output["checkpoints"]
                print(json.dumps(output, indent=2, ensure_ascii=False))
            else:
                # 输出摘要
                print(f"📋 项目状态: {wf.project_id}")
                print(f"   当前阶段: {state.get('current_phase', 'N/A')}")
                print(f"   当前 Session ID: {state.get('current_session_id', 'N/A')}")
                print(f"   检查点数量: {len(state.get('checkpoints', []))}")
            
            sys.exit(0)
            
        except FileNotFoundError:
            logger.error("❌ workflow_state.json 不存在，请先初始化项目")
            sys.exit(ERR_STATE_NOT_FOUND)
        except Exception as e:
            logger.error(f"❌ 获取状态失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "state-recover":
        """恢复工作流状态"""
        try:
            # 获取恢复建议
            recovery_plan = wf.recover_state()
            
            if args.checkpoint_id:
                # 从指定的检查点恢复
                logger.info(f"🔄 从检查点 {args.checkpoint_id} 恢复...")
                # 这里可以根据 checkpoint_id 恢复状态
                # 由于实际恢复逻辑复杂，这里仅输出建议
                logger.info("ℹ️  状态恢复功能需要进一步实现")
                logger.info("💡 建议: 使用 workflow_state.json 中的最新检查点信息手动恢复")
            else:
                # 输出恢复建议
                print(f"📋 状态恢复建议:")
                print(json.dumps(recovery_plan, indent=2, ensure_ascii=False))
            
            sys.exit(0)
            
        except FileNotFoundError:
            logger.error("❌ workflow_state.json 不存在")
            sys.exit(ERR_STATE_NOT_FOUND)
        except Exception as e:
            logger.error(f"❌ 状态恢复失败: {e}")
            sys.exit(ERR_INTERNAL)

    # ============================================================
    # [REQ-001] SessionMonitor CLI 命令处理
    # ============================================================
    
    elif args.command == "session-register":
        """注册子任务会话"""
        try:
            # 验证必填参数非空
            if not args.session_id or not args.session_id.strip():
                logger.error("❌ --session-id 不能为空")
                sys.exit(ERR_PARAM_INVALID)
            
            # 检查是否已存在
            existing = wf.session_monitor.get_session(args.session_id)
            if existing:
                logger.error(f"❌ Session {args.session_id} 已存在")
                sys.exit(ERR_SESSION_EXISTS)
            
            # 注册新 session
            new_session = wf.session_monitor.register_session(
                session_id=args.session_id,
                agent_id=args.agent,
                phase=args.phase,
                label=args.label,
                task_summary=args.summary or "",
                expected_artifacts=args.expected_artifacts,
                parent_id=args.parent_id
            )
            
            logger.info(f"✅ 注册成功: {args.session_id}")
            print(json.dumps(new_session, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 注册失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "session-poll":
        """轮询更新会话状态"""
        try:
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 更新状态（通过内部方法更新字段）
            if args.status:
                wf.session_monitor._update_session_field(args.session_id, "status", args.status)
            if args.progress:
                wf.session_monitor._update_session_field(args.session_id, "progress", args.progress)
            
            # 更新 lastActivityAt
            wf.session_monitor._update_session_field(args.session_id, "lastActivityAt", 
                                                      wf.session_monitor._get_utc_timestamp())
            
            # 获取更新后的 session
            updated = wf.session_monitor.get_session(args.session_id)
            logger.info(f"✅ 状态已更新: {args.session_id} -> {args.status or 'unchanged'}")
            print(json.dumps(updated, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 更新失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "session-complete":
        """标记会话完成"""
        try:
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 标记完成
            updated = wf.session_monitor.mark_completed(
                session_id=args.session_id,
                artifacts=args.artifacts
            )
            
            if updated:
                logger.info(f"✅ 任务完成: {args.session_id}")
                print(json.dumps(updated, indent=2, ensure_ascii=False))
                sys.exit(0)
            else:
                logger.error(f"❌ 标记完成失败")
                sys.exit(ERR_SESSION_INVALID_STATE)
            
        except Exception as e:
            logger.error(f"❌ 标记完成失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "session-fail":
        """标记会话失败"""
        try:
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 解析失败类型
            try:
                failure_type = FailureType(args.error_type.upper())
            except ValueError:
                failure_type = FailureType.UNKNOWN
            
            # 标记失败
            updated = wf.session_monitor.mark_failed(
                session_id=args.session_id,
                failure_type=failure_type,
                reason=args.error
            )
            
            if updated:
                logger.info(f"✅ 任务已标记失败: {args.session_id}")
                print(json.dumps(updated, indent=2, ensure_ascii=False))
                sys.exit(0)
            else:
                logger.error(f"❌ 标记失败失败")
                sys.exit(ERR_SESSION_INVALID_STATE)
            
        except Exception as e:
            logger.error(f"❌ 标记失败失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "session-detect-stuck":
        """检测并标记卡死的会话"""
        try:
            # 如果指定了超时时间，临时覆盖阈值
            if args.timeout:
                # 临时修改默认阈值
                from src.core import session_monitor as sm_module
                original_default = sm_module.STUCK_THRESHOLDS["_default"]
                sm_module.STUCK_THRESHOLDS["_default"] = args.timeout
                stuck_sessions = wf.session_monitor.detect_stuck_sessions()
                sm_module.STUCK_THRESHOLDS["_default"] = original_default
            else:
                stuck_sessions = wf.session_monitor.detect_stuck_sessions()
            
            logger.info(f"✅ 检测完成: 发现 {len(stuck_sessions)} 个卡死任务")
            print(json.dumps({
                "stuck_count": len(stuck_sessions),
                "stuck_sessions": stuck_sessions
            }, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 检测失败: {e}")
            sys.exit(ERR_INTERNAL)

    # ============================================================
    # [REQ-002] RetryDispatcher CLI 命令处理
    # ============================================================
    
    elif args.command == "retry-classify":
        """失败分类"""
        try:
            # 初始化 RetryDispatcher
            retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)
            
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 检查 session 状态是否为 FAILED
            if session.get("status") != "FAILED":
                logger.warning(f"⚠️  只能对 FAILED 状态的 session 进行分类，当前状态: {session.get('status')}")
            
            # 分类失败
            failure_type = retry_dispatcher.classify_failure(session_id=args.session_id)
            
            result = {
                "session_id": args.session_id,
                "failure_type": failure_type,
                "retryable": failure_type in [FailureType.TIMEOUT.value, FailureType.TRUNCATED.value, 
                                               FailureType.API_RATE_LIMIT.value]
            }
            
            logger.info(f"✅ 分类完成: {args.session_id} -> {failure_type}")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 分类失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "retry-decide":
        """重试决策"""
        try:
            # 初始化 RetryDispatcher
            retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)
            
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 获取重试决策
            should_retry, reason = retry_dispatcher.should_retry(args.session_id)
            
            # 计算退避时间（指数退避: 10 * 2^retryCount，与 RetryDispatcher 一致）
            retry_count = session.get("retryCount", 0)
            backoff_seconds = (
                RetryDispatcher.backoff_seconds_for_retry(retry_count) if should_retry else 0
            )
            
            result = {
                "session_id": args.session_id,
                "should_retry": should_retry,
                "reason": reason,
                "retry_count": retry_count,
                "max_retries": retry_dispatcher.MAX_RETRIES,
                "backoff_seconds": backoff_seconds
            }
            
            logger.info(f"✅ 决策完成: {args.session_id} -> {'可重试' if should_retry else '不可重试'}")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 决策失败: {e}")
            sys.exit(ERR_INTERNAL)
    
    elif args.command == "retry-prepare":
        """准备重派任务"""
        try:
            # 初始化 RetryDispatcher
            retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)
            
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 准备重派决策
            decision = retry_dispatcher.prepare_retry(
                session_id=args.session_id,
                original_task=args.original_task
            )
            
            if not decision.should_retry:
                logger.warning(f"⚠️  不可重试: {decision.reason}")
                result = {
                    "session_id": args.session_id,
                    "should_retry": False,
                    "reason": decision.reason
                }
                print(json.dumps(result, indent=2, ensure_ascii=False))
                sys.exit(0)
            
            # 生成新的 session ID
            retry_count = session.get("retryCount", 0) + 1
            new_session_id = f"{args.session_id}:retry:{retry_count}"
            
            # 注册新 session（继承原 session 的信息）
            new_session = wf.session_monitor.register_session(
                session_id=new_session_id,
                agent_id=session.get("agentId"),
                phase=session.get("phase"),
                label=f"[重试] {session.get('label', '')}",
                task_summary=decision.enhanced_task[:200],
                expected_artifacts=session.get("expectedArtifacts", []),
                parent_id=args.session_id
            )
            
            # 记录重试关系
            wf.session_monitor.record_retry(
                old_session_id=args.session_id,
                new_session_id=new_session_id,
                reason=decision.reason
            )
            
            result = {
                "session_id": args.session_id,
                "should_retry": True,
                "new_session_id": new_session_id,
                "new_session_status": new_session.get("status"),
                "backoff_seconds": decision.backoff_seconds,
                "enhanced_task": decision.enhanced_task,
                "reason": decision.reason
            }
            
            logger.info(f"✅ 重派准备完成: {args.session_id} -> {new_session_id}")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 准备重派失败: {e}")
            sys.exit(ERR_RETRY_PREPARE_FAILED)
    
    elif args.command == "retry-notify":
        """生成人工介入通知"""
        try:
            # 初始化 RetryDispatcher
            retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)
            
            # 验证 session 存在
            session = wf.session_monitor.get_session(args.session_id)
            if not session:
                logger.error(f"❌ Session {args.session_id} 不存在")
                sys.exit(ERR_SESSION_NOT_FOUND)
            
            # 构建通知
            notification = retry_dispatcher.build_human_notification(
                session_id=args.session_id,
                project_name=args.repo
            )
            
            # 保存通知到文件
            notifications_dir = wf.project_staging_dir / "notifications"
            notifications_dir.mkdir(parents=True, exist_ok=True)
            
            # 使用 session ID 和时间戳生成文件名
            timestamp = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S")
            safe_session_id = args.session_id.replace(":", "_").replace("/", "_")
            notification_file = notifications_dir / f"human_intervention_{safe_session_id}_{timestamp}.md"
            
            try:
                with open(notification_file, "w", encoding="utf-8") as f:
                    f.write(notification)
                logger.info(f"✅ 通知已保存: {notification_file}")
            except Exception as e:
                logger.warning(f"⚠️  保存通知文件失败: {e}")
            
            # 输出通知（exists() 在目录不可读时可能 OSError，与写入失败一致处理）
            try:
                saved = notification_file.exists()
            except OSError:
                saved = False
            result = {
                "session_id": args.session_id,
                "notification": notification,
                "file_path": str(notification_file) if saved else None
            }
            
            logger.info(f"✅ 人工介入通知已生成: {args.session_id}")
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)
            
        except Exception as e:
            logger.error(f"❌ 生成通知失败: {e}")
            sys.exit(ERR_RETRY_NOTIFY_FAILED)

# ============================================================
# [REQ-003] 辅助函数
# ============================================================

def _get_next_phase(current_phase):
    """根据当前阶段确定下一阶段"""
    PHASE_ORDER = ["discovery", "requirement", "architect", "code", "review", "approve", "merge"]
    
    if current_phase is None:
        return PHASE_ORDER[0]
    
    try:
        idx = PHASE_ORDER.index(current_phase)
        if idx + 1 < len(PHASE_ORDER):
            return PHASE_ORDER[idx + 1]
        else:
            return None  # 最后一个阶段，没有下一阶段
    except ValueError:
        raise ValueError(f"Invalid phase: {current_phase}. Valid phases: {PHASE_ORDER}")


def _get_current_session_id():
    """获取当前会话 ID"""
    return os.getenv("PM_CURRENT_SESSION", "agent:pm:main")


def _write_approval_history(wf, phase, result):
    """写入审核历史到 approval_history.json"""
    history_path = wf.approval_history_file
    history = []
    if history_path.exists():
        with open(history_path, "r") as f:
            history = json.load(f)
    
    history.append({
        "phase": phase,
        "approver": "Human Expert",
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "status": "APPROVED",
        "items_reviewed": result.items_reviewed,
        "review_score": result.score if hasattr(result, 'score') else None
    })
    
    with open(history_path, "w") as f:
        json.dump(history, f, indent=2)


if __name__ == "__main__":
    main()
