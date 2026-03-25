#!/usr/bin/env python3
"""VRT CLI 入口：环境引导、解析参数、初始化 WorkflowManager、分发子命令。"""
import json
import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import dotenv

# Determine paths
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)

# Load env from parent directory (project-manager)
env_path = os.path.join(parent_dir, ".env")
dotenv.load_dotenv(env_path)

# Add parent directory to sys.path
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from src.core.workflow import WorkflowManager
from src.utils.error_codes import ERR_RESOURCE_NOT_FOUND

from src.cli.parser import build_parser
from src.cli.commands import dispatch

# Setup Logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


def load_config(path):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    return {}


def main():
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    config_path = os.path.join(parent_dir, "data", "config.json")
    config = load_config(config_path)
    sc_config = config.get("source_control", {})

    provider = os.getenv("VRT_SC_PROVIDER", sc_config.get("provider", "github"))
    namespace = os.getenv("VRT_SC_NAMESPACE", sc_config.get("namespace"))

    wf = None
    repo_id = None
    if hasattr(args, "repo") and args.repo:
        repo_id = args.repo.split("/")[-1]

        if args.command == "status":
            vrt_root = os.getenv(
                "VRT_WORKSPACE_ROOT",
                "/home/rancle/.openclaw/workspace/virtual-rnd-team",
            )
            project_dir_with_projects = Path(vrt_root) / "projects" / repo_id
            project_dir_without_projects = Path(vrt_root) / repo_id
            has_staging = (
                (project_dir_with_projects / ".staging").exists()
                or (project_dir_without_projects / ".staging").exists()
            )
            if not has_staging:
                logger.error(f"❌ Project '{args.repo}' not initialized")
                sys.exit(ERR_RESOURCE_NOT_FOUND)

        wf = WorkflowManager(project_id=repo_id, logger=logger)

    ctx = SimpleNamespace(
        logger=logger,
        config_path=config_path,
        config=config,
        provider=provider,
        namespace=namespace,
        repo_id=repo_id,
    )
    dispatch(args, wf, ctx)


if __name__ == "__main__":
    main()
