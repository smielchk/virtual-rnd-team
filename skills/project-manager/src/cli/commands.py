#!/usr/bin/env python3
"""CLI 子命令分发（实现见 cli/handlers/）。"""
from src.cli.handlers.basic import run_init, run_scaffold
from src.cli.handlers.gates import (
    run_approve,
    run_audit,
    run_check,
    run_promote,
    run_review,
    run_status,
)
from src.cli.handlers.retry_cmd import (
    run_retry_classify,
    run_retry_decide,
    run_retry_notify,
    run_retry_prepare,
)
from src.cli.handlers.session_cmd import (
    run_session_complete,
    run_session_detect_stuck,
    run_session_fail,
    run_session_poll,
    run_session_register,
)
from src.cli.handlers.workflow_state import run_phase_advance, run_state_get, run_state_recover


def dispatch(args, wf, ctx):
    """ctx: namespace with logger, config_path, config, provider, namespace, repo_id."""
    if args.command == "scaffold":
        return run_scaffold(args, wf, ctx)
    if args.command == "init":
        run_init(args, wf, ctx)
    elif args.command == "approve":
        run_approve(args, wf, ctx)
    elif args.command == "check":
        run_check(args, wf, ctx)
    elif args.command == "audit":
        run_audit(args, wf, ctx)
    elif args.command == "promote":
        run_promote(args, wf, ctx)
    elif args.command == "status":
        run_status(args, wf, ctx)
    elif args.command == "review":
        run_review(args, wf, ctx)
    elif args.command == "phase-advance":
        run_phase_advance(args, wf, ctx)
    elif args.command == "state-get":
        run_state_get(args, wf, ctx)
    elif args.command == "state-recover":
        run_state_recover(args, wf, ctx)
    elif args.command == "session-register":
        run_session_register(args, wf, ctx)
    elif args.command == "session-poll":
        run_session_poll(args, wf, ctx)
    elif args.command == "session-complete":
        run_session_complete(args, wf, ctx)
    elif args.command == "session-fail":
        run_session_fail(args, wf, ctx)
    elif args.command == "session-detect-stuck":
        run_session_detect_stuck(args, wf, ctx)
    elif args.command == "retry-classify":
        run_retry_classify(args, wf, ctx)
    elif args.command == "retry-decide":
        run_retry_decide(args, wf, ctx)
    elif args.command == "retry-prepare":
        run_retry_prepare(args, wf, ctx)
    elif args.command == "retry-notify":
        run_retry_notify(args, wf, ctx)
