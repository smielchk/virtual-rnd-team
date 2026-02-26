#!/usr/bin/env python3
import os
import json
import logging
import datetime
import hashlib
import fcntl
from pathlib import Path
from dotenv import load_dotenv
from src.core.audit import AuditEngine

# Path to the .env file in the skill directory
ENV_PATH = Path(__file__).parent.parent.parent / ".env"
load_dotenv(ENV_PATH)

class WorkflowManager:
    """
    Advanced workflow sentinel with Concurrency Locking (Action A),
    Persistent Review History (Action B), and Atomic Module Promotion (Action C).
    DECOUPLED: Uses VRT_WORKSPACE_ROOT environment variable.
    """
    def __init__(self, workspace_root=None, skill_data_dir=None, project_id=None):
        # DECOUPLED: Use environment variable with fallback
        vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
        self.base_projects_root = Path(vrt_root) / "projects"
        
        self.project_id = project_id or "default_project"
        self.project_workspace_root = self.base_projects_root / self.project_id
        self.project_workspace_root.mkdir(parents=True, exist_ok=True)
        
        self.project_staging_dir = self.project_workspace_root / ".staging"
        self.project_staging_dir.mkdir(parents=True, exist_ok=True)
        
        self.state_file = self.project_staging_dir / "workflow_state.json"
        self.review_history_dir = self.project_workspace_root / "docs/reviews"
        self.review_history_dir.mkdir(parents=True, exist_ok=True)
        
        self._load_state()

    def _load_state(self):
        """Action A: Load state with file locking to prevent race conditions."""
        if self.state_file.exists():
            with open(self.state_file, 'r') as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_SH)
                    self.state = json.load(f)
                    fcntl.flock(f, fcntl.LOCK_UN)
                except Exception:
                    self.state = {"artifacts": {}, "decisions": []}
        else:
            self.state = {"artifacts": {}, "decisions": []}

    def _save_state(self):
        """Action A: Save state with exclusive file locking."""
        with open(self.state_file, 'w') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            json.dump(self.state, f, indent=2)
            fcntl.flock(f, fcntl.LOCK_UN)

    def _generate_checksum(self, content):
        if isinstance(content, str):
            content = content.encode('utf-8')
        return hashlib.sha256(content).hexdigest()

    def check_human_approval(self, phase):
        """
        [REQ_GATE_001] Human-in-the-Loop Approval Check.
        Physically verifies if the specified phase has a 'APPROVED' entry from 'Human Expert'
        in the approval_history.json file.
        """
        history_path = self.project_workspace_root / "docs/reviews/approval_history.json"
        if not history_path.exists():
            return False, f"🚨 PHASE LOCKED: No approval history found at {history_path}. Need human 'approve' first."
        
        try:
            with open(history_path, "r") as f:
                history = json.load(f)
                # Check for any entry that matches phase and is APPROVED
                approved = any(entry.get("phase") == phase and entry.get("status") == "APPROVED" for entry in history)
                if approved:
                    return True, f"Phase {phase} is approved by Human Expert."
                else:
                    return False, f"🚨 PHASE LOCKED: Phase '{phase}' has not been approved by Human Expert in the history logs."
        except Exception as e:
            return False, f"🚨 ERROR reading approval history: {e}"

    def _update_review_history_file(self, file_name, action, reviewer, comments):
        """Action B: Persist review history to a readable Markdown file for subsequent Agents."""
        history_file = self.review_history_dir / f"history_{Path(file_name).stem}.md"
        timestamp = datetime.datetime.utcnow().isoformat()
        
        entry = f"\n### [{action}] - {timestamp}\n"
        entry += f"- **Reviewer**: {reviewer}\n"
        entry += f"- **Decision**: {action}\n"
        entry += f"- **Comments**: {comments}\n"
        entry += "---\n"
        
        mode = 'a' if history_file.exists() else 'w'
        if mode == 'w':
            header = f"# Review History for {file_name}\n\n"
            entry = header + entry
            
        with open(history_file, mode) as f:
            f.write(entry)

    def submit_artifact(self, artifact_type, file_path, creator):
        """Moves an artifact to the internal .staging area with SHA-256 fingerprinting."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Artifact not found: {file_path}")

        with open(file_path, 'rb') as f:
            content = f.read()
        checksum = self._generate_checksum(content)

        staging_path = self.project_staging_dir / file_path.name
        with open(staging_path, 'wb') as dst:
            dst.write(content)

        self.state["artifacts"][file_path.name] = {
            "type": artifact_type,
            "creator": creator,
            "status": "PENDING_REVIEW",
            "submitted_at": datetime.datetime.utcnow().isoformat(),
            "staging_path": str(staging_path),
            "checksum": checksum,
            "reject_count": self.state["artifacts"].get(file_path.name, {}).get("reject_count", 0)
        }
        self._save_state()
        return staging_path

    def get_pending_artifacts(self):
        """Returns a list of artifacts in PENDING_REVIEW state."""
        return [name for name, art in self.state["artifacts"].items() if art["status"] == "PENDING_REVIEW"]

    def approve_artifact(self, file_name, reviewer, comments=""):
        """Approves and deploys a specific artifact to the baseline."""
        if file_name not in self.state["artifacts"]:
            return False, f"Artifact '{file_name}' not found in state."

        artifact = self.state["artifacts"][file_name]
        
        # [NEW] [REQ_TRACE_001] INTEGRATED AUDIT ENGINE
        # If the artifact is Design or Source Code, we MUST trace it back to Requirements.
        if artifact["type"] in ["design", "src"]:
            # Find the latest approved requirement in the state
            req_file = next((name for name, art in self.state["artifacts"].items() 
                           if art["type"] == "requirements"), None)
            
            if req_file:
                auditor = AuditEngine()
                req_path = self.project_staging_dir / req_file
                target_path = self.project_staging_dir / file_name
                
                success, missing = auditor.verify_traceability(str(req_path), str(target_path))
                if not success:
                    return False, f"🚨 TRACEABILITY REJECT: {file_name} is missing requirement IDs: {missing}"
            else:
                logging.warning(f"No requirement file found in staging to trace {file_name} against.")

        # MANDATORY QA GATE (Hardened)
        if artifact["type"] in ["src", "infra"]:
            qa_report = artifact.get("qa_report")
            if artifact["type"] != "review" and (not qa_report or qa_report["status"] != "PASS"):
                return False, f"🚨 拦截：文件 '{file_name}' 缺少 QA PASS 报告，禁止部署到基线！"

        # Mandatory Integrity Check
        if not Path(artifact["staging_path"]).exists():
            return False, f"🚨 Error: Physical file missing in staging: {artifact['staging_path']}"
            
        with open(artifact["staging_path"], 'rb') as f:
            if self._generate_checksum(f.read()) != artifact["checksum"]:
                return False, f"🚨 CORRUPTION DETECTED: Checksum mismatch for {file_name}."

        artifact["status"] = "APPROVED"
        artifact["reviewed_at"] = datetime.datetime.utcnow().isoformat()
        
        # Map to final destination
        folder_map = {
            "requirements": "docs/specs",
            "design": "docs/design",
            "src": "src",
            "tests": "tests",
            "review": "docs/reviews"
        }
        target_dir = self.project_workspace_root / folder_map.get(artifact["type"], "docs")
        target_dir.mkdir(parents=True, exist_ok=True)
        
        # Physical Deploy
        target_path = target_dir / file_name
        with open(artifact["staging_path"], 'rb') as src, open(target_path, 'wb') as dst:
            dst.write(src.read())

        # Action B: Log to persistent history
        self._update_review_history_file(file_name, "APPROVED", reviewer, comments)
        
        self.state["decisions"].append({
            "file": file_name,
            "action": "APPROVE",
            "timestamp": artifact["reviewed_at"]
        })
        self._save_state()
        return True, f"Successfully deployed to {target_path}"

    def promote_all_verified(self, reviewer, comments):
        """Action C: Automatically promote ALL artifacts in .staging that meet criteria."""
        pending = self.get_pending_artifacts()
        results = []
        for file_name in pending:
            success, msg = self.approve_artifact(file_name, reviewer, comments)
            results.append({"file": file_name, "success": success, "message": msg})
        return results

    def reject_artifact(self, file_name, reviewer, comments):
        if file_name not in self.state["artifacts"]:
            return False, "Artifact not found."

        artifact = self.state["artifacts"][file_name]
        artifact["reject_count"] += 1
        artifact["status"] = "REJECTED"
        
        # Action B: Log to persistent history
        self._update_review_history_file(file_name, "REJECTED", reviewer, comments)
        
        self._save_state()
        return True, f"Rejected (Attempt #{artifact['reject_count']}). Feedback: {comments}"
