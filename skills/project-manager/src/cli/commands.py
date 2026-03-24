#!/usr/bin/env python3
"""CLI 子命令分发与实现。"""
import json
import os
import subprocess
import sys
import datetime
from pathlib import Path

from src.core.audit import AuditEngine
from src.core.intelligence import IntelligenceEngine
from src.core.healer import SelfHealer
from src.connectors.gitcode import GitCodeConnector
from src.core.session_monitor import FailureType
from src.core.retry_dispatcher import RetryDispatcher
from src.utils.error_codes import (
    ERR_PARAM_INVALID,
    ERR_RESOURCE_NOT_FOUND,
    ERR_INTERNAL,
    ERR_SESSION_EXISTS,
    ERR_SESSION_NOT_FOUND,
    ERR_SESSION_INVALID_STATE,
    ERR_RETRY_PREPARE_FAILED,
    ERR_RETRY_NOTIFY_FAILED,
    ERR_PHASE_APPROVE_FAILED,
    ERR_STATE_NOT_FOUND,
    ERR_STATE_CORRUPTED,
)
from src.cli.helpers import (
    exit_phase_value_error,
    get_current_session_id,
    next_workflow_phase_after_approve,
)


def dispatch(args, wf, ctx):
    """ctx: namespace with logger, config_path, config, provider, namespace, repo_id."""
    logger = ctx.logger
    config_path = ctx.config_path
    config = ctx.config
    provider = ctx.provider
    namespace = ctx.namespace
    repo_id = ctx.repo_id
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
        
        # [REQ-003] 审核通过后自动推进：CLI 阶段名 → 工作流阶段名（见 helpers.next_workflow_phase_after_approve）
        try:
            next_phase = next_workflow_phase_after_approve(args.phase)
            if not next_phase:
                logger.info(f"ℹ️  {args.phase} 是最后一个阶段，无需推进")
            else:
                current_session_id = get_current_session_id()
                advance_result = wf.advance_phase(
                    new_phase=next_phase,
                    session_id=current_session_id
                )
                logger.info(f"✅ 阶段已自动推进: {args.phase} → {next_phase}")
                print(json.dumps(advance_result, indent=2, ensure_ascii=False))
        except ValueError as e:
            logger.warning(f"⚠️  自动推进阶段失败（但不影响审核）: {e}")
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
        final = getattr(args, "final", False)
        success, msg = wf.promote_release(release_version=release_ver, final=final)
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
            exit_phase_value_error(e)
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
