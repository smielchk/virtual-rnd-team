#!/usr/bin/env python3
"""session-* 子命令。"""
import json
import sys

from src.core.session_monitor import FailureType
from src.utils.error_codes import (
    ERR_PARAM_INVALID,
    ERR_INTERNAL,
    ERR_SESSION_EXISTS,
    ERR_SESSION_NOT_FOUND,
    ERR_SESSION_INVALID_STATE,
)


def run_session_register(args, wf, ctx):
    logger = ctx.logger
    try:
        if not args.session_id or not args.session_id.strip():
            logger.error("❌ --session-id 不能为空")
            sys.exit(ERR_PARAM_INVALID)

        existing = wf.session_monitor.get_session(args.session_id)
        if existing:
            logger.error(f"❌ Session {args.session_id} 已存在")
            sys.exit(ERR_SESSION_EXISTS)

        new_session = wf.session_monitor.register_session(
            session_id=args.session_id,
            agent_id=args.agent,
            phase=args.phase,
            label=args.label,
            task_summary=args.summary or "",
            expected_artifacts=args.expected_artifacts,
            parent_id=args.parent_id,
        )

        logger.info(f"✅ 注册成功: {args.session_id}")
        print(json.dumps(new_session, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 注册失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_session_poll(args, wf, ctx):
    logger = ctx.logger
    try:
        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        if args.status:
            wf.session_monitor._update_session_field(args.session_id, "status", args.status)
        if args.progress:
            wf.session_monitor._update_session_field(args.session_id, "progress", args.progress)

        wf.session_monitor._update_session_field(
            args.session_id, "lastActivityAt", wf.session_monitor._get_utc_timestamp()
        )

        updated = wf.session_monitor.get_session(args.session_id)
        logger.info(f"✅ 状态已更新: {args.session_id} -> {args.status or 'unchanged'}")
        print(json.dumps(updated, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 更新失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_session_complete(args, wf, ctx):
    logger = ctx.logger
    try:
        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        updated = wf.session_monitor.mark_completed(session_id=args.session_id, artifacts=args.artifacts)

        if updated:
            logger.info(f"✅ 任务完成: {args.session_id}")
            print(json.dumps(updated, indent=2, ensure_ascii=False))
            sys.exit(0)
        else:
            logger.error("❌ 标记完成失败")
            sys.exit(ERR_SESSION_INVALID_STATE)

    except Exception as e:
        logger.error(f"❌ 标记完成失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_session_fail(args, wf, ctx):
    logger = ctx.logger
    try:
        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        try:
            failure_type = FailureType(args.error_type.upper())
        except ValueError:
            failure_type = FailureType.UNKNOWN

        updated = wf.session_monitor.mark_failed(
            session_id=args.session_id,
            failure_type=failure_type,
            reason=args.error,
        )

        if updated:
            logger.info(f"✅ 任务已标记失败: {args.session_id}")
            print(json.dumps(updated, indent=2, ensure_ascii=False))
            sys.exit(0)
        else:
            logger.error("❌ 标记失败失败")
            sys.exit(ERR_SESSION_INVALID_STATE)

    except Exception as e:
        logger.error(f"❌ 标记失败失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_session_detect_stuck(args, wf, ctx):
    logger = ctx.logger
    try:
        stuck_sessions = wf.session_monitor.detect_stuck_sessions(override_default_threshold_sec=args.timeout)

        logger.info(f"✅ 检测完成: 发现 {len(stuck_sessions)} 个卡死任务")
        print(json.dumps({"stuck_count": len(stuck_sessions), "stuck_sessions": stuck_sessions}, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 检测失败: {e}")
        sys.exit(ERR_INTERNAL)
