#!/usr/bin/env python3
import json
import logging
import os
import argparse
import sys
import subprocess
import datetime
import dotenv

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
    parser = argparse.ArgumentParser(description="VRT Project Orchestrator v3.6.0")
    subparsers = parser.add_subparsers(dest="command")

    # init
    init_parser = subparsers.add_parser("init", help="Initialize project workspace")
    init_parser.add_argument("--repo", required=True)
    init_parser.add_argument("--desc", required=False)
    init_parser.add_argument("--mode", choices=["standard", "incremental"], default=None, help="Project mode (Auto-detected if omitted)")

    # scaffold
    scaffold_parser = subparsers.add_parser("scaffold", help="Generate anchored requirements")
    scaffold_parser.add_argument("--req", required=True)
    scaffold_parser.add_argument("--out", required=True)
    scaffold_parser.add_argument("--feature", required=True, help="Feature code prefix for REQ IDs (e.g., LOGIN)")

    # approve
    approve_parser = subparsers.add_parser("approve", help="Human expert approval")
    approve_parser.add_argument("--repo", required=True)
    approve_parser.add_argument("--phase", required=True, choices=["discovery", "requirement", "design", "dev", "test"])

    # check
    check_parser = subparsers.add_parser("check", help="Verify physical approval lock")
    check_parser.add_argument("--repo", required=True)
    check_parser.add_argument("--phase", required=True, choices=["discovery", "requirement", "design", "dev", "test"])

    # audit
    audit_parser = subparsers.add_parser("audit", help="Manual ID traceability scan")
    audit_parser.add_argument("--repo", required=True)
    audit_parser.add_argument("--source", required=True)
    audit_parser.add_argument("--target", required=True)

    # promote
    promote_parser = subparsers.add_parser("promote", help="Final atomic promotion to baseline")
    promote_parser.add_argument("--repo", required=True)
    promote_parser.add_argument("--final", action="store_true", help="Perform scorched earth cleanup after promotion")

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
        wf = WorkflowManager(project_id=repo_id, logger=logger)
    else:
        wf = None
    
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
        wf.logger.info(f"✍️ Recording Human Approval for {args.phase}...")
        # Approval logic handled inside main for direct JSON write for now, 
        # but integrated with WorkflowManager paths.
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
        if not success: sys.exit(1)

    elif args.command == "promote":
        logger.info("📦 Commencing Atomic Promotion...")
        release_ver = f"v{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        success, msg = wf.promote_release(release_version=release_ver, final=args.final)
        if success:
            logger.info(f"✅ PROMOTED: {msg}")
        else:
            logger.error(f"❌ PROMOTION FAILED: {msg}")
            sys.exit(1)

    elif args.command == "scaffold":
        engine = IntelligenceEngine(logger=logger, config_path=config_path)
        tasks = engine.analyze_requirement(args.req)
        if not tasks: sys.exit(1)
        
        feature_code = args.feature.strip().upper()
        with open(args.out, "w") as f:
            f.write(f"# Requirements: {args.req}\nStatus: PENDING_APPROVAL\n\n")
            for i, task in enumerate(tasks):
                req_id = f"REQ_{feature_code}_{i+1:03}"
                f.write(f"## [{req_id}] {task.get('title')}\n{task.get('body')}\n\n")
        logger.info(f"✅ Scaffolded: {args.out} with feature namespace [{feature_code}]")

if __name__ == "__main__":
    main()
