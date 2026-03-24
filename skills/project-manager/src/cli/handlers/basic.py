#!/usr/bin/env python3
"""scaffold / init 子命令。"""
import os
import subprocess
import sys

from src.core.intelligence import IntelligenceEngine
from src.core.healer import SelfHealer
from src.connectors.gitcode import GitCodeConnector
from src.utils.error_codes import ERR_PARAM_INVALID


def run_scaffold(args, wf, ctx):
    logger = ctx.logger
    config_path = ctx.config_path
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


def run_init(args, wf, ctx):
    logger = ctx.logger
    namespace = ctx.namespace
    repo_id = ctx.repo_id
    provider = ctx.provider

    full_repo_path = f"{namespace}/{repo_id}" if namespace and "/" not in args.repo else args.repo
    logger.info(f"🚀 Initializing VRT Project: {full_repo_path} (Mode: {args.mode})...")

    healer = SelfHealer(wf.project_workspace_root)
    healer.heal()

    gitignore_path = wf.project_workspace_root / ".gitignore"
    if not gitignore_path.exists():
        with open(gitignore_path, "w") as f:
            f.write(".staging/\n.env\n__pycache__/\n*.pyc\nvenv/\n.venv/\n*.log\n*.sha256\n")
        logger.info("✅ Created .gitignore with Hardened filters.")

    if args.mode:
        wf.set_project_mode(args.mode)

    try:
        if provider == "gitcode":
            connector = GitCodeConnector(logger=logger)
            connector.create_repo(full_repo_path, description=args.desc)
        else:
            subprocess.run(["gh", "repo", "create", full_repo_path, "--private", "--add-readme"], check=False)
        logger.info(f"✅ Remote repository ready: {full_repo_path}")
    except Exception as e:
        logger.warning(f"Repo creation skipped/failed: {e}")
