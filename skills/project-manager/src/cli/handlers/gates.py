#!/usr/bin/env python3
"""approve / check / audit / promote / status / review 子命令。"""
import datetime
import json
import sys
from pathlib import Path

from src.utils.utc_time import utc_now
from src.core.audit import AuditEngine
from src.cli.helpers import (
    get_current_session_id,
    next_workflow_phase_after_approve,
    resolve_existing_path_for_review,
)
from src.utils.error_codes import (
    ERR_INTERNAL,
    ERR_RESOURCE_NOT_FOUND,
    ERR_PHASE_APPROVE_FAILED,
)


def run_approve(args, wf, ctx):
    logger = ctx.logger
    wf.logger.info(f"✍️ Recording Human Approval for {args.phase}...")

    phase_artifact_map = {
        "requirement": {
            "patterns": ["*_spec.md"],
            "dir": "specs",
            "type": "requirements",
        },
        "design": {
            "patterns": ["*_design.md"],
            "dir": "design",
            "type": "design",
        },
        "dev": {
            "patterns": ["traceability_manifest.md", "traceability_manifest.json"],
            "dir": "src",
            "type": "src",
        },
        "test": {
            "patterns": ["*_report.md", "*_test_report.md", "test_report.md"],
            "dir": "tests",
            "type": "test",
        },
        "discovery": {
            "patterns": ["*.md"],
            "dir": "reviews",
            "type": "review",
        },
    }

    phase_config = phase_artifact_map.get(args.phase)
    all_passed = True

    skip_review = getattr(args, "skip_review", False)
    if skip_review:
        logger.warning(
            "⚠️ 已使用 --skip-review：跳过 ReviewEngine 自动审核（请确保人工已审阅产出物）"
        )

    if phase_config and not skip_review:
        staging_dir = wf.project_staging_dir
        artifact_dir = staging_dir / phase_config["dir"]

        artifacts_to_review = []
        seen_resolved = set()

        def _add_review_path(candidate: Path) -> None:
            key = resolve_existing_path_for_review(candidate, logger)
            if key is None:
                return
            if key in seen_resolved:
                return
            seen_resolved.add(key)
            artifacts_to_review.append(candidate)

        if artifact_dir.exists():
            for pattern in phase_config["patterns"]:
                for p in artifact_dir.glob(pattern):
                    _add_review_path(p)
        if not artifacts_to_review:
            for pattern in phase_config["patterns"]:
                for p in staging_dir.glob(pattern):
                    _add_review_path(p)

        if "artifacts" in wf.state:
            for artifact_name, artifact_info in wf.state["artifacts"].items():
                artifact_type = artifact_info.get("type", "")
                if artifact_type == phase_config["type"] or (
                    phase_config["type"] == "requirements" and artifact_type in ["requirements", "spec"]
                ):
                    artifact_path = Path(artifact_info.get("staging_path", ""))
                    if artifact_path.exists():
                        _add_review_path(artifact_path)
                    else:
                        alt_path = staging_dir / artifact_name
                        if alt_path.exists():
                            _add_review_path(alt_path)

        if artifacts_to_review:
            for artifact_path in artifacts_to_review:
                if not artifact_path.exists():
                    continue

                result = wf.review_engine.run_review(
                    artifact_path=str(artifact_path),
                    artifact_type=phase_config["type"],
                    session_id="manual",
                )

                if not result.passed:
                    logger.error(f"🚨 Review FAILED [{phase_config['type']}] for {artifact_path.name}")
                    logger.error(f"   Score: {result.score:.2f}")
                    for failure in result.blocking_failures:
                        logger.error(f"   - {failure}")
                    all_passed = False
                else:
                    logger.info(
                        f"✅ Review PASSED [{phase_config['type']}] for {artifact_path.name} - score: {result.score:.2f}"
                    )
                    if result.non_blocking_warnings:
                        for warning in result.non_blocking_warnings:
                            logger.warning(f"   ⚠️  {warning}")
        else:
            logger.error(f"❌ No artifacts found for phase '{args.phase}', approval blocked")
            all_passed = False
    elif phase_config and skip_review:
        all_passed = True

    if not all_passed:
        logger.error("❌ Approval blocked: Review failures detected")
        sys.exit(ERR_PHASE_APPROVE_FAILED)

    history_path = wf.approval_history_file
    history = []
    if history_path.exists():
        with open(history_path, "r") as f:
            history = json.load(f)

    history.append(
        {
            "phase": args.phase,
            "approver": "Human Expert",
            "timestamp": utc_now().isoformat(),
            "status": "APPROVED",
        }
    )
    with open(history_path, "w") as f:
        json.dump(history, f, indent=2)
    logger.info(f"✅ UNLOCKED: {args.phase}")

    try:
        next_phase = next_workflow_phase_after_approve(args.phase)
        if not next_phase:
            logger.info(f"ℹ️  {args.phase} 是最后一个阶段，无需推进")
        else:
            current_session_id = get_current_session_id()
            advance_result = wf.advance_phase(new_phase=next_phase, session_id=current_session_id)
            logger.info(f"✅ 阶段已自动推进: {args.phase} → {next_phase}")
            print(json.dumps(advance_result, indent=2, ensure_ascii=False))
    except ValueError as e:
        logger.warning(f"⚠️  自动推进阶段失败（但不影响审核）: {e}")
    except Exception as e:
        logger.warning(f"⚠️  自动推进阶段失败（但不影响审核）: {e}")


def run_check(args, wf, ctx):
    logger = ctx.logger
    passed, msg = wf.check_human_approval(args.phase)
    if passed:
        logger.info(f"✅ GATE OPEN: {msg}")
        sys.exit(0)
    else:
        logger.error(f"❌ GATE CLOSED: {msg}")
        sys.exit(1)


def run_audit(args, wf, ctx):
    logger = ctx.logger
    auditor = AuditEngine(logger=logger)
    success, _ = auditor.verify_traceability(args.source, args.target)
    if not success:
        sys.exit(ERR_INTERNAL)


def run_promote(args, wf, ctx):
    logger = ctx.logger
    logger.info("📦 Commencing Atomic Promotion...")
    release_ver = f"v{utc_now().strftime('%Y%m%d%H%M%S')}"
    final = getattr(args, "final", False)
    success, msg = wf.promote_release(release_version=release_ver, final=final)
    if success:
        logger.info(f"✅ PROMOTED: {msg}")
    else:
        logger.error(f"❌ PROMOTION FAILED: {msg}")
        sys.exit(ERR_INTERNAL)


def run_status(args, wf, ctx):
    logger = ctx.logger
    try:
        summary = wf.session_monitor.get_summary()
        stats = summary.get("statistics", {})

        if args.json:
            output = {
                "project": args.repo,
                "statistics": stats,
                "stuck_sessions": summary.get("stuck_sessions", []),
                "failed_sessions": summary.get("failed_sessions", []),
            }
            print(json.dumps(output, indent=2, ensure_ascii=False))
        else:
            logger.info(f"📊 项目健康状态: {args.repo}")
            logger.info(
                f"   总任务: {stats.get('total', 0)}    "
                f"运行中: {stats.get('running', 0)}    "
                f"已完成: {stats.get('completed', 0)}    "
                f"卡死: {stats.get('stuck', 0)}    "
                f"失败: {stats.get('failed', 0)}"
            )

            stuck = summary.get("stuck_sessions", [])
            if stuck:
                logger.warning("⚠️ 卡死任务:")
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
                    logger.warning(
                        f"   - [{sess.get('agentId', 'unknown')}] {sess.get('label', 'unknown')} "
                        f"(idle={idle_str})"
                    )

            failed = summary.get("failed_sessions", [])
            if failed:
                logger.error("❌ 失败任务:")
                for sess in failed:
                    logger.error(f"   - {sess.get('label', 'unknown')}: {sess.get('lastError', 'unknown')}")

        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Failed to get status: {e}")
        sys.exit(ERR_INTERNAL)


def run_review(args, wf, ctx):
    logger = ctx.logger
    artifact_path = Path(args.artifact)

    if not artifact_path.exists():
        logger.error(f"❌ Artifact not found: {artifact_path}")
        sys.exit(ERR_RESOURCE_NOT_FOUND)

    try:
        result = wf.review_engine.run_review(
            artifact_path=str(artifact_path),
            artifact_type=args.type,
            session_id="manual",
        )

        if result.passed:
            logger.info(f"✅ Review PASSED [{args.type}] - score: {result.score:.2f}")
            if result.non_blocking_warnings:
                logger.warning("⚠️  Warnings:")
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
