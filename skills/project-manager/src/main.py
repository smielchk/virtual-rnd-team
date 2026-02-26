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
from src.core.audit import AuditEngine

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

    # Command: Audit (Manual ID Scan)
    audit_parser = subparsers.add_parser("audit", help="Physically verify ID traceability")
    audit_parser.add_argument("--repo", required=True)
    audit_parser.add_argument("--source", required=True, help="Source file (e.g. PRD)")
    audit_parser.add_argument("--target", required=True, help="Target file (e.g. Design/Code)")

    # Command: Approve (Human-in-the-Loop Lock)
    approve_parser = subparsers.add_parser("approve", help="Human expert approves the current phase")
    approve_parser.add_argument("--repo", required=True, help="Repository name")
    approve_parser.add_argument("--phase", required=True, choices=["requirement", "design", "dev", "test"], help="Phase to approve")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # Initialize Components
    config_path = os.path.join(parent_dir, "data", "config.json")
    config = load_config(config_path)

    sc_config = config.get("source_control", {})
    # [DECOUPLING] Prioritize Environment Variables over config.json
    provider = os.getenv("VRT_SC_PROVIDER", sc_config.get("provider", "github"))
    default_namespace = os.getenv("VRT_SC_NAMESPACE", sc_config.get("namespace"))
    
    if provider == "gitcode":
        connector = GitCodeConnector(logger=logger)
        logger.info(f"Using GitCode Connector (Namespace: {default_namespace})")
    else:
        token_env = sc_config.get("github_token_env", "GITHUB_TOKEN")
        connector = GitHubConnector(logger=logger, token_env=token_env)

    # Dispatch Commands
    if args.command == "init":
        # ... (keep existing init logic) ...
        pass

    elif args.command == "approve":
        # Use WorkflowManager to handle project path logic
        repo_name = args.repo.split('/')[-1]
        from src.core.workflow import WorkflowManager
        wf = WorkflowManager(project_id=repo_name)
        
        project_path = wf.project_workspace_root
        history_path = project_path / "docs/reviews/approval_history.json"
        
        os.makedirs(os.path.dirname(history_path), exist_ok=True)
        
        history = []
        if os.path.exists(history_path):
            with open(history_path, "r") as f:
                history = json.load(f)
        
        import datetime
        history.append({
            "phase": args.phase,
            "approver": "Human Expert (Dr. Duan)",
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "status": "APPROVED"
        })
        
        with open(history_path, "w") as f:
            json.dump(history, f, indent=2)
        
        logger.info(f"✅ PHASE APPROVED: {args.phase}. Process UNLOCKED for next stage.")

    elif args.command == "audit":
        auditor = AuditEngine(logger=logger)
        success, missing = auditor.verify_traceability(args.source, args.target)
        if not success:
            sys.exit(1)

    elif args.command == "launch":
        repo_name = args.repo.split('/')[-1]
        from src.core.workflow import WorkflowManager
        wf = WorkflowManager(project_id=repo_name)
        
        # [HARDENED GATE] Check if the FROM phase has human approval
        # If we are launching FROM requirement TO design, the requirement must be approved.
        is_approved, msg = wf.check_human_approval(args.from_phase)
        if not is_approved:
            logger.error(f"❌ Launch Denied: {msg}")
            sys.exit(1)
            
        logger.info(f"🚀 Launching from {args.from_phase} to {args.to_phase}...")
        # (Rest of launch logic...)

    elif args.command == "scaffold":
        engine = IntelligenceEngine(logger=logger, config_path=config_path)
        logger.info(f"Generating requirements for: {args.req}")
        tasks = engine.analyze_requirement(args.req)
        
        if not tasks:
            logger.error("❌ Failed to generate tasks. Please check your LLM config or raw requirement text.")
            sys.exit(1)

        # Save to markdown with full requirement detail (RTM-Ready)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w") as f:
            f.write(f"# Requirements: {args.req}\n")
            f.write(f"Status: PENDING_APPROVAL\n")
            f.write(f"Generated at: {datetime.datetime.utcnow().isoformat()}\n\n")
            
            for i, task in enumerate(tasks):
                req_id = f"REQ_{i+1:03}"
                f.write(f"## [{req_id}] {task.get('title', 'Untitled Task')}\n")
                
                # Render Body / Details
                body = task.get('body', 'No details provided.')
                f.write(f"{body}\n\n")
                
                # Render Metadata
                f.write(f"- **Estimation**: {task.get('estimation', 'N/A')} SP\n")
                f.write(f"- **Labels**: {', '.join(task.get('labels', []))}\n")
                f.write("\n---\n")
            
            f.write(f"\n\n> ### 🛡️ PM 门禁提示\n")
            f.write(f"> 本需求文档已完成锚点化。请专家审阅后执行：\n")
            f.write(f"> `openclaw pm approve --repo {project_id} --phase requirement` 以解锁架构设计阶段。\n")
            
        logger.info(f"✅ Scaffold complete. Anchored requirements saved to {args.out}")

if __name__ == "__main__":
    main()
