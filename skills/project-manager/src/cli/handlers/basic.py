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
            f.write(".staging/\n.env\n__pycache__/\n*.pyc\nvenv/\n.venv/\n*.log\n*.sha256\nworkflow_state.json.lock\n.gitkeep\n")
        logger.info("✅ Created .gitignore with Hardened filters.")

    if args.mode:
        wf.set_project_mode(args.mode)

    remote_url = ""
    try:
        if provider == "gitcode":
            connector = GitCodeConnector(logger=logger)
            connector.create_repo(full_repo_path, description=args.desc)
            # Fetch token to construct authenticated URL
            import os
            token = os.environ.get("GITCODE_TOKEN", "")
            remote_url = f"https://oauth2:{token}@gitcode.com/{full_repo_path}.git" if token else f"https://gitcode.com/{full_repo_path}.git"
        else:
            subprocess.run(["gh", "repo", "create", full_repo_path, "--private", "--add-readme"], check=False)
            remote_url = f"https://github.com/{full_repo_path}.git"
        logger.info(f"✅ Remote repository ready: {full_repo_path}")
    except Exception as e:
        logger.warning(f"Repo creation skipped/failed: {e}")

    # Local Git initialization and tracking (strictly isolated to standard new projects)
    repo_dir = str(wf.project_workspace_root)
    is_incremental = getattr(args, "mode", None) == "incremental"
    has_git = (wf.project_workspace_root / ".git").exists()
    
    if not has_git and not is_incremental:
        try:
            subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
            logger.info("✅ Local git repository initialized.")
            
            if remote_url:
                # Check if remote exists
                remotes = subprocess.run(["git", "remote"], cwd=repo_dir, capture_output=True, text=True).stdout
                if "origin" in remotes:
                    subprocess.run(["git", "remote", "remove", "origin"], cwd=repo_dir, check=True)
                subprocess.run(["git", "remote", "add", "origin", remote_url], cwd=repo_dir, check=True)
                logger.info("✅ Remote 'origin' configured.")
                
                # Initial commit to allow setting upstream
                subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
                # Only commit if there are changes
                status = subprocess.run(["git", "status", "--porcelain"], cwd=repo_dir, capture_output=True, text=True).stdout
                if status.strip():
                    subprocess.run(["git", "commit", "-m", "chore: initial commit"], cwd=repo_dir, check=True, capture_output=True)
                    subprocess.run(["git", "push", "-u", "origin", "master"], cwd=repo_dir, check=True, capture_output=True)
                    logger.info("✅ Initial commit pushed and tracking branch set.")
        except Exception as e:
            logger.error(f"Failed to setup local git tracking: {e}")
    else:
        logger.info("ℹ️ Skipped local Git initialization (Incremental mode or .git already exists).")
