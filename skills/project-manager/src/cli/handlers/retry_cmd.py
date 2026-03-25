#!/usr/bin/env python3
"""retry-* 子命令。"""
import json
import sys

from src.utils.utc_time import utc_now
from src.core.session_monitor import FailureType
from src.core.retry_dispatcher import RetryDispatcher
from src.cli.helpers import write_retry_notification_file
from src.utils.error_codes import (
    ERR_INTERNAL,
    ERR_SESSION_NOT_FOUND,
    ERR_RETRY_PREPARE_FAILED,
    ERR_RETRY_NOTIFY_FAILED,
)


def run_retry_classify(args, wf, ctx):
    logger = ctx.logger
    try:
        retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)

        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        if session.get("status") != "FAILED":
            logger.warning(f"⚠️  只能对 FAILED 状态的 session 进行分类，当前状态: {session.get('status')}")

        failure_type = retry_dispatcher.classify_failure(session_id=args.session_id)

        result = {
            "session_id": args.session_id,
            "failure_type": failure_type,
            "retryable": failure_type
            in [
                FailureType.TIMEOUT.value,
                FailureType.TRUNCATED.value,
                FailureType.API_RATE_LIMIT.value,
            ],
        }

        logger.info(f"✅ 分类完成: {args.session_id} -> {failure_type}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 分类失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_retry_decide(args, wf, ctx):
    logger = ctx.logger
    try:
        retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)

        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        should_retry, reason = retry_dispatcher.should_retry(args.session_id)

        retry_count = session.get("retryCount", 0)
        backoff_seconds = RetryDispatcher.backoff_seconds_for_retry(retry_count) if should_retry else 0

        result = {
            "session_id": args.session_id,
            "should_retry": should_retry,
            "reason": reason,
            "retry_count": retry_count,
            "max_retries": retry_dispatcher.MAX_RETRIES,
            "backoff_seconds": backoff_seconds,
        }

        logger.info(f"✅ 决策完成: {args.session_id} -> {'可重试' if should_retry else '不可重试'}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 决策失败: {e}")
        sys.exit(ERR_INTERNAL)


def run_retry_prepare(args, wf, ctx):
    logger = ctx.logger
    try:
        retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)

        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        decision = retry_dispatcher.prepare_retry(session_id=args.session_id, original_task=args.original_task)

        if not decision.should_retry:
            logger.warning(f"⚠️  不可重试: {decision.reason}")
            result = {"session_id": args.session_id, "should_retry": False, "reason": decision.reason}
            print(json.dumps(result, indent=2, ensure_ascii=False))
            sys.exit(0)

        retry_count = session.get("retryCount", 0) + 1
        new_session_id = f"{args.session_id}:retry:{retry_count}"

        new_session = wf.session_monitor.register_session(
            session_id=new_session_id,
            agent_id=session.get("agentId"),
            phase=session.get("phase"),
            label=f"[重试] {session.get('label', '')}",
            task_summary=decision.enhanced_task[:200],
            expected_artifacts=session.get("expectedArtifacts", []),
            parent_id=args.session_id,
        )

        wf.session_monitor.record_retry(
            old_session_id=args.session_id,
            new_session_id=new_session_id,
            reason=decision.reason,
        )

        result = {
            "session_id": args.session_id,
            "should_retry": True,
            "new_session_id": new_session_id,
            "new_session_status": new_session.get("status"),
            "backoff_seconds": decision.backoff_seconds,
            "enhanced_task": decision.enhanced_task,
            "reason": decision.reason,
        }

        logger.info(f"✅ 重派准备完成: {args.session_id} -> {new_session_id}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 准备重派失败: {e}")
        sys.exit(ERR_RETRY_PREPARE_FAILED)


def run_retry_notify(args, wf, ctx):
    logger = ctx.logger
    try:
        retry_dispatcher = RetryDispatcher(wf.session_monitor, logger=logger)

        session = wf.session_monitor.get_session(args.session_id)
        if not session:
            logger.error(f"❌ Session {args.session_id} 不存在")
            sys.exit(ERR_SESSION_NOT_FOUND)

        notification = retry_dispatcher.build_human_notification(session_id=args.session_id, project_name=args.repo)

        notifications_dir = wf.project_staging_dir / "notifications"
        notifications_dir.mkdir(parents=True, exist_ok=True)

        timestamp = utc_now().strftime("%Y%m%d%H%M%S")
        safe_session_id = args.session_id.replace(":", "_").replace("/", "_")
        notification_file = notifications_dir / f"human_intervention_{safe_session_id}_{timestamp}.md"

        saved = write_retry_notification_file(notification_file, notification, logger)
        result = {
            "session_id": args.session_id,
            "notification": notification,
            "file_path": str(notification_file) if saved else None,
        }

        logger.info(f"✅ 人工介入通知已生成: {args.session_id}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(0)

    except Exception as e:
        logger.error(f"❌ 生成通知失败: {e}")
        sys.exit(ERR_RETRY_NOTIFY_FAILED)
