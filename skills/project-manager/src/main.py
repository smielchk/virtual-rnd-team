#!/usr/bin/env python3
import json
import logging
import os
import argparse
import sys
import subprocess
import datetime
import dotenv
from pathlib import Path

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
from src.core.session_monitor import SessionMonitor
from src.core.review_engine import ReviewEngine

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

    # status
    status_parser = subparsers.add_parser("status", help="Show project health status")
    status_parser.add_argument("--repo", required=True)
    status_parser.add_argument("--json", action="store_true", help="Output in JSON format")

    # review
    review_parser = subparsers.add_parser("review", help="Auto-review artifact")
    review_parser.add_argument("--repo", required=True)
    review_parser.add_argument("--artifact", required=True, help="Path to artifact file")
    review_parser.add_argument("--type", required=True, 
                               choices=["requirements", "design", "src", "review", "test"],
                               help="Artifact type")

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
        
        # [FIX] For status command, check if project exists before initializing WorkflowManager
        # (which auto-creates directories)
        if args.command == "status":
            vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
            # Check both with and without "projects" subdirectory to match WorkflowManager behavior
            project_dir_with_projects = Path(vrt_root) / "projects" / repo_id
            project_dir_without_projects = Path(vrt_root) / repo_id
            
            # Project exists if either structure has a .staging directory
            has_staging = ((project_dir_with_projects / ".staging").exists() or 
                          (project_dir_without_projects / ".staging").exists())
            
            if not has_staging:
                logger.error(f"❌ Project '{args.repo}' not initialized")
                sys.exit(1)
        
        wf = WorkflowManager(project_id=repo_id, logger=logger)
    else:
        wf = None
    
    # Commands that don't require repo
    if args.command == "scaffold":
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
        return
    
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
        # [Step 4] Pre-approval review gate
        wf.logger.info(f"✍️ Recording Human Approval for {args.phase}...")
        
        # Phase to artifact mapping (dirs are relative to .staging/, aligned with promote_release)
        phase_artifact_map = {
            "requirement": {
                "patterns": ["*_spec.md"],
                "dir": "specs",
                "type": "requirements"
            },
            "design": {
                "patterns": ["*_design.md"],
                "dir": "design",
                "type": "design"
            },
            "dev": {
                "patterns": ["traceability_manifest.md", "traceability_manifest.json"],
                "dir": "src",
                "type": "src"
            },
            "test": {
                "patterns": ["*_report.md", "*_test_report.md", "test_report.md"],
                "dir": "tests",
                "type": "test"
            },
            "discovery": {
                "patterns": ["*.md"],
                "dir": "reviews",
                "type": "review"
            }
        }
        
        # Find artifacts for this phase
        phase_config = phase_artifact_map.get(args.phase)
        all_passed = True
        
        if phase_config:
            staging_dir = wf.project_staging_dir
            artifact_dir = staging_dir / phase_config["dir"]
            
            artifacts_to_review = []
            seen_resolved = set()
            
            def _add_review_path(candidate: Path) -> None:
                if not candidate.exists():
                    return
                try:
                    key = candidate.resolve()
                except OSError:
                    return
                if key in seen_resolved:
                    return
                seen_resolved.add(key)
                artifacts_to_review.append(candidate)
            
            # 1) Physical staging first (canonical: promote_release uses .staging/<dir>/, not workflow_state)
            if artifact_dir.exists():
                for pattern in phase_config["patterns"]:
                    for p in artifact_dir.glob(pattern):
                        _add_review_path(p)
            if not artifacts_to_review:
                for pattern in phase_config["patterns"]:
                    for p in staging_dir.glob(pattern):
                        _add_review_path(p)
            
            # 2) workflow_state.json (legacy submit_artifact / approve_artifact paths)
            if "artifacts" in wf.state:
                for artifact_name, artifact_info in wf.state["artifacts"].items():
                    artifact_type = artifact_info.get("type", "")
                    if (artifact_type == phase_config["type"] or
                            (phase_config["type"] == "requirements" and artifact_type in ["requirements", "spec"])):
                        artifact_path = Path(artifact_info.get("staging_path", ""))
                        if artifact_path.exists():
                            _add_review_path(artifact_path)
                        else:
                            alt_path = staging_dir / artifact_name
                            if alt_path.exists():
                                _add_review_path(alt_path)
            
            # Review each artifact
            if artifacts_to_review:
                for artifact_path in artifacts_to_review:
                    if not artifact_path.exists():
                        continue
                        
                    result = wf.review_engine.run_review(
                        artifact_path=str(artifact_path),
                        artifact_type=phase_config["type"],
                        session_id="manual"
                    )
                    
                    if not result.passed:
                        logger.error(f"🚨 Review FAILED [{phase_config['type']}] for {artifact_path.name}")
                        logger.error(f"   Score: {result.score:.2f}")
                        for failure in result.blocking_failures:
                            logger.error(f"   - {failure}")
                        all_passed = False
                    else:
                        logger.info(f"✅ Review PASSED [{phase_config['type']}] for {artifact_path.name} - score: {result.score:.2f}")
                        if result.non_blocking_warnings:
                            for warning in result.non_blocking_warnings:
                                logger.warning(f"   ⚠️  {warning}")
            else:
                # No artifacts found for this phase
                logger.error(f"❌ No artifacts found for phase '{args.phase}', approval blocked")
                all_passed = False
        
        if not all_passed:
            logger.error(f"❌ Approval blocked: Review failures detected")
            sys.exit(1)
        
        # Original approval logic (if review passed)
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
        success, msg = wf.promote_release(release_version=release_ver)
        if success:
            logger.info(f"✅ PROMOTED: {msg}")
        else:
            logger.error(f"❌ PROMOTION FAILED: {msg}")
            sys.exit(1)

    elif args.command == "status":
        # Show project health status
        try:
            summary = wf.session_monitor.get_summary()
            stats = summary.get("statistics", {})
            
            if args.json:
                # JSON output
                output = {
                    "project": args.repo,
                    "statistics": stats,
                    "stuck_sessions": summary.get("stuck_sessions", []),
                    "failed_sessions": summary.get("failed_sessions", [])
                }
                print(json.dumps(output, indent=2, ensure_ascii=False))
            else:
                # Human-readable output
                logger.info(f"📊 项目健康状态: {args.repo}")
                logger.info(f"   总任务: {stats.get('total', 0)}    "
                           f"运行中: {stats.get('running', 0)}    "
                           f"已完成: {stats.get('completed', 0)}    "
                           f"卡死: {stats.get('stuck', 0)}    "
                           f"失败: {stats.get('failed', 0)}")
                
                # Show stuck sessions
                stuck = summary.get("stuck_sessions", [])
                if stuck:
                    logger.warning(f"⚠️ 卡死任务:")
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
                        logger.warning(f"   - [{sess.get('agentId', 'unknown')}] {sess.get('label', 'unknown')} "
                                      f"(idle={idle_str})")
                
                # Show failed sessions
                failed = summary.get("failed_sessions", [])
                if failed:
                    logger.error(f"❌ 失败任务:")
                    for sess in failed:
                        logger.error(f"   - {sess.get('label', 'unknown')}: {sess.get('lastError', 'unknown')}")
            
            sys.exit(0)
        except Exception as e:
            logger.error(f"❌ Failed to get status: {e}")
            sys.exit(1)

    elif args.command == "review":
        # Auto-review artifact
        artifact_path = Path(args.artifact)
        
        if not artifact_path.exists():
            logger.error(f"❌ Artifact not found: {artifact_path}")
            sys.exit(2)
        
        try:
            result = wf.review_engine.run_review(
                artifact_path=str(artifact_path),
                artifact_type=args.type,
                session_id="manual"
            )
            
            if result.passed:
                logger.info(f"✅ Review PASSED [{args.type}] - score: {result.score:.2f}")
                if result.non_blocking_warnings:
                    logger.warning("⚠️ Warnings:")
                    for warning in result.non_blocking_warnings:
                        logger.warning(f"   - {warning}")
                sys.exit(0)
            else:
                logger.error(f"🚨 Review FAILED [{args.type}] - score: {result.score:.2f}")
                logger.error("Blocking Failures:")
                for failure in result.blocking_failures:
                    logger.error(f"   - {failure}")
                sys.exit(1)
        except Exception as e:
            logger.error(f"❌ Review failed: {e}")
            sys.exit(2)

if __name__ == "__main__":
    main()
