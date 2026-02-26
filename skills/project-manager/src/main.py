#!/usr/bin/env python3
import json
import logging
import os
import argparse
import sys
import subprocess
import dotenv

# Load env
dotenv.load_dotenv()

# Add the parent directory of 'src' to sys.path so that 'src' can be imported
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

# Import custom modules
from src.connectors.github import GitHubConnector
from src.connectors.gitcode import GitCodeConnector
from src.core.resource import ResourceManager
from src.core.phase import PhaseManager
from src.core.sync import SyncManager
from src.reports.report import ReportGenerator
from src.core.intelligence import IntelligenceEngine
from src.core.healer import SelfHealer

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
    # DECOUPLED: Use VRT_WORKSPACE_ROOT from .env
    vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
    
    parser = argparse.ArgumentParser(description="Project Control Center 2.0")
    subparsers = parser.add_subparsers(dest="command")

    # Command: Init (Create Repo + Config)
    init_parser = subparsers.add_parser("init", help="Initialize a new project")
    init_parser.add_argument("--repo", required=True, help="GitHub repository name (owner/repo)")
    init_parser.add_argument("--desc", required=False, help="Project description")

    # Command: Scaffold (Generate Requirements)
    scaffold_parser = subparsers.add_parser("scaffold", help="Generate requirements using AI/Template")
    scaffold_parser.add_argument("--req", required=True, help="Raw requirement description")
    scaffold_parser.add_argument("--out", required=True, help="Output markdown file path")

    # Command: Import (Markdown -> GitHub Issues)
    import_parser = subparsers.add_parser("import", help="Import tasks from local file to GitHub")
    import_parser.add_argument("--file", required=True, help="Local markdown file")
    import_parser.add_argument("--repo", required=True, help="Target repository")

    # Command: Launch Phase (Transition Gate)
    launch_parser = subparsers.add_parser("launch", help="Transition to next phase")
    launch_parser.add_argument("--repo", required=True, help="Repository name")
    launch_parser.add_argument("--from", dest="from_phase", required=True, choices=["requirement", "design", "dev"])
    launch_parser.add_argument("--to", dest="to_phase", required=True, choices=["design", "dev", "test"])

    # Command: Sync (Bi-directional)
    sync_parser = subparsers.add_parser("sync", help="Sync local file status with GitHub")
    sync_parser.add_argument("--repo", required=True, help="Repository name")
    sync_parser.add_argument("--file", required=True, help="Local markdown file")

    # Command: Status (Generate Report)
    status_parser = subparsers.add_parser("status", help="Generate project status report")
    status_parser.add_argument("--repo", required=True, help="Repository name")
    status_parser.add_argument("--out", required=False, default="REPORT.md", help="Output report file")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Initialize Components
    config_path = os.path.join(parent_dir, "data", "config.json")
    config = load_config(config_path)

    sc_config = config.get("source_control", {})
    provider = sc_config.get("provider", "github")
    default_namespace = sc_config.get("namespace")
    
    if provider == "gitcode":
        connector = GitCodeConnector(logger=logger)
        logger.info(f"Using GitCode Connector (Namespace: {default_namespace})")
    else:
        token_env = sc_config.get("github_token_env", "GITHUB_TOKEN")
        connector = GitHubConnector(logger=logger, token_env=token_env)

    # Dispatch Commands
    if args.command == "init":
        # Determine full repo path (namespace/name)
        input_repo = args.repo
        if '/' not in input_repo and default_namespace:
            full_repo_path = f"{default_namespace}/{input_repo}"
            logger.info(f"Applying default namespace: {full_repo_path}")
        else:
            full_repo_path = input_repo

        project_id = full_repo_path.split('/')[-1]
        project_path = os.path.join(vrt_root, "projects", project_id)
        
        # Self-Heal project root
        healer = SelfHealer(project_path)
        healer.heal()

        # Init Logic
        logger.info(f"Initializing project: {full_repo_path}...")
        try:
            # 1. Create Repo (if not exists)
            if provider == "gitcode":
                try:
                    connector.create_repo(full_repo_path, description=args.desc)
                    logger.info(f"Project initialized on GitCode: {full_repo_path}")
                except Exception as e:
                    logger.warning(f"Repo creation skipped/failed: {e}")
            else:
                cmd = ["gh", "repo", "create", full_repo_path, "--private", "--add-readme"]
                if args.desc: cmd.extend(["--description", args.desc])
                subprocess.run(cmd, check=False)
                logger.info(f"Project initialized on GitHub: {full_repo_path}")
            
            # 2. Create Labels from Config
            sources = config.get("sources", {})
            colors = {"requirements": "0E8A16", "design": "1D76DB", "development": "F9D0C4", "test": "C2E0C6"}
            
            for key, data in sources.items():
                for label_name in data.get("labels", []):
                    if provider == "gitcode":
                        connector.create_label(full_repo_path, label_name, colors.get(key, "CCCCCC"), description=f"{key.title()} Phase Task")
                    else:
                        subprocess.run(["gh", "label", "create", label_name, "--repo", full_repo_path, "--color", colors.get(key, "CCCCCC")], check=False)
            
            # 3. Create .gitignore to filter out local-only metadata (Staging)
            gitignore_path = os.path.join(project_path, ".gitignore")
            with open(gitignore_path, "w") as f:
                f.write(".staging/\n__pycache__/\n*.pyc\n.env\n")
            logger.info(f".gitignore created at {gitignore_path} to exclude non-baseline assets.")
                
            logger.info("Project init complete.")
        except Exception as e:
            logger.error(f"Init failed: {e}")

    elif args.command == "scaffold":
        pass

if __name__ == "__main__":
    main()
