#!/usr/bin/env python3
import os
import json
import logging
import datetime
import hashlib
from pathlib import Path

class WorkflowManager:
    """
    Self-contained workflow sentinel for project-manager.
    Enforces quality gates (Approve/Reject) with Project-level physical isolation.
    REFACTORED: Staging and State now reside WITHIN the project root (.staging).
    """
    def __init__(self, workspace_root, skill_data_dir, project_id=None):
        # HARDENED: Base root for all projects
        self.base_projects_root = Path("/home/rancle/.openclaw/workspace/virtual-rnd-team/projects")
        self.project_id = project_id or "default_project"
        
        # Physical Isolation: The Project Root
        self.project_workspace_root = self.base_projects_root / self.project_id
        self.project_workspace_root.mkdir(parents=True, exist_ok=True)
        
        # UNIFIED STAGING: Now inside the project root as a hidden directory
        self.project_staging_dir = self.project_workspace_root / ".staging"
        self.project_staging_dir.mkdir(parents=True, exist_ok=True)
        
        # State and Metadata moved to unified staging
        self.state_file = self.project_staging_dir / "workflow_state.json"
        
        self._load_state()

    def _load_state(self):
        if self.state_file.exists():
            with open(self.state_file, 'r') as f:
                self.state = json.load(f)
        else:
            self.state = {"artifacts": {}, "decisions": []}

    def _save_state(self):
        with open(self.state_file, 'w') as f:
            json.dump(self.state, f, indent=2)

    def _generate_checksum(self, content):
        """Generates a SHA-256 checksum for the content."""
        if isinstance(content, str):
            content = content.encode('utf-8')
        return hashlib.sha256(content).hexdigest()

    def submit_artifact(self, artifact_type, file_path, creator):
        """Moves an artifact to the internal .staging area with SHA-256 fingerprinting."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Artifact not found: {file_path}")

        # Read content and calculate fingerprint
        with open(file_path, 'rb') as f:
            content = f.read()
        
        checksum = self._generate_checksum(content)

        # Physical move to .staging
        staging_path = self.project_staging_dir / file_path.name
        with open(staging_path, 'wb') as dst:
            dst.write(content)

        # Write sidecar fingerprint file
        checksum_path = staging_path.with_suffix(staging_path.suffix + ".sha256")
        with open(checksum_path, 'w') as f:
            f.write(checksum)

        self.state["artifacts"][file_path.name] = {
            "type": artifact_type,
            "creator": creator,
            "status": "PENDING_REVIEW",
            "submitted_at": datetime.datetime.utcnow().isoformat(),
            "staging_path": str(staging_path),
            "checksum": checksum,
            "reject_count": 0
        }
        self._save_state()
        return staging_path

    def verify_integrity(self, file_name):
        """Verifies integrity using project-local .staging metadata."""
        if file_name not in self.state["artifacts"]:
            return False, "Artifact not tracked."
        
        artifact = self.state["artifacts"][file_name]
        physical_path = Path(artifact["staging_path"])
        
        if not physical_path.exists():
            return False, "🚨 DATA LOSS: File missing from .staging!"
            
        with open(physical_path, 'rb') as f:
            current_content = f.read()
        
        current_checksum = self._generate_checksum(current_content)
        
        if current_checksum == artifact["checksum"]:
            return True, "Integrity Verified."
        else:
            return False, f"🚨 CORRUPTION: File {file_name} checksum mismatch in .staging!"

    def approve_artifact(self, file_name, reviewer, comments=""):
        """Approves and deploys from .staging to the visible project tree."""
        if file_name not in self.state["artifacts"]:
            return False, "Artifact not found in .staging."

        # MANDATORY INTEGRITY CHECK
        is_valid, msg = self.verify_integrity(file_name)
        if not is_valid:
            return False, msg

        artifact = self.state["artifacts"][file_name]
        
        # QUALITY GATE CHECK
        if artifact["type"] in ["infra", "src"]:
            qa_report = artifact.get("qa_report")
            if not qa_report or qa_report["status"] != "PASS":
                return False, f"🚨 BLOCKER: '{file_name}' requires a PASSING QA report."

        artifact["status"] = "APPROVED"
        artifact["reviewed_at"] = datetime.datetime.utcnow().isoformat()
        artifact["reviewer"] = reviewer
        
        # Deploy to final project-based absolute path
        folder_map = {
            "requirements": "docs/specs",
            "architecture": "docs/design",
            "design": "docs/design",
            "src": "src",
            "tests": "tests",
            "review": "docs/reviews",
            "infra": "db" if file_name.endswith(".sql") else "."
        }
        sub_dir = folder_map.get(artifact["type"], "docs")
        
        target_dir = self.project_workspace_root / sub_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / file_name
        
        staging_path = Path(artifact["staging_path"])
        with open(staging_path, 'rb') as src, open(target_path, 'wb') as dst:
            dst.write(src.read())

        self.state["decisions"].append({
            "file": file_name,
            "action": "APPROVE",
            "reviewer": reviewer,
            "comments": comments,
            "timestamp": artifact["reviewed_at"]
        })
        self._save_state()
        return True, f"Approved and deployed to {target_path}"

    def reject_artifact(self, file_name, reviewer, comments):
        """Rejects an artifact within the .staging context."""
        if file_name not in self.state["artifacts"]:
            return False, "Artifact not found."

        artifact = self.state["artifacts"][file_name]
        artifact["reject_count"] = artifact.get("reject_count", 0) + 1
        artifact["status"] = "REJECTED"
        artifact["feedback"] = comments
        
        self.state["decisions"].append({
            "file": file_name,
            "action": "REJECT",
            "reviewer": reviewer,
            "comments": comments,
            "reject_count": artifact["reject_count"],
            "timestamp": datetime.datetime.utcnow().isoformat()
        })
        self._save_state()
        
        rework_instruction = f"### [REJECTED] '{file_name}' failed review (Attempt #{artifact['reject_count']}).\n"
        rework_instruction += f"**Feedback**: {comments}\n"
        return True, rework_instruction
