#!/usr/bin/env python3
import os
import json
import logging
import datetime
import hashlib
import fcntl
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from src.core.audit import AuditEngine

# Path to the .env file in the skill directory
ENV_PATH = Path(__file__).parent.parent.parent / ".env"
load_dotenv(ENV_PATH)

class WorkflowManager:
    """
    [VRT CORE v3.6.0] Unified Physical Orchestration Hub.
    Consolidates file staging, human approval gates, and automated ID traceability.
    Completely decoupled from legacy Issue-based logic.
    """
    def __init__(self, workspace_root=None, project_id=None, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        
        # 1. Physical Path Setup (Decoupled)
        vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
        self.base_projects_root = Path(vrt_root) / "projects"
        
        self.project_id = project_id or "default_project"
        self.project_workspace_root = self.base_projects_root / self.project_id
        self.project_workspace_root.mkdir(parents=True, exist_ok=True)
        
        # [V3.6.3-ADAPT] Dynamic Source Root Detection
        self.src_root = self._detect_src_root()
        
        self.project_staging_dir = self.project_workspace_root / ".staging"
        self.project_staging_dir.mkdir(parents=True, exist_ok=True)
        
        # 2. State & History Persistence
        self.state_file = self.project_staging_dir / "workflow_state.json"
        self.approval_history_file = self.project_workspace_root / "docs/reviews/approval_history.json"
        self.review_history_dir = self.project_workspace_root / "docs/reviews"
        self.review_history_dir.mkdir(parents=True, exist_ok=True)
        
        self._load_state()

    def _detect_src_root(self):
        """[V3.6.3-ADAPT] Intelligent fallback for non-standard directory structures."""
        standard_src = self.project_workspace_root / "src"
        if standard_src.exists() and standard_src.is_dir():
            self.logger.info(f"Standard source directory detected: {standard_src}")
            return standard_src
        
        # Fallback to root for incremental projects or non-standard layouts
        self.logger.warning(f"No 'src' dir found in {self.project_id}. Falling back to root as source.")
        return self.project_workspace_root

    def _load_state(self):
        """Loads state with mandatory file locking."""
        if self.state_file.exists():
            with open(self.state_file, 'r') as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_SH)
                    self.state = json.load(f)
                    # [V3.6.1] Self-heal project mode if missing
                    if "project_mode" not in self.state:
                        self.state["project_mode"] = "standard"
                    fcntl.flock(f, fcntl.LOCK_UN)
                except Exception:
                    self.state = {"artifacts": {}, "decisions": [], "version": "3.7.5", "project_mode": "standard"}
        else:
            # [V3.7.6-AUTO] Intelligent Mode Inference
            # If .git exists, it's likely an existing repo -> Incremental Mode
            inferred_mode = "standard"
            if (self.project_workspace_root / ".git").exists():
                inferred_mode = "incremental"
                self.logger.info(f"Existing git repo detected. Auto-setting mode to '{inferred_mode}'.")
            
            self.state = {"artifacts": {}, "decisions": [], "version": "3.7.6", "project_mode": inferred_mode}

    def set_project_mode(self, mode):
        """[MODE_SENSITIVE] Sets the project to 'standard' or 'incremental'."""
        if mode in ["standard", "incremental"]:
            self.state["project_mode"] = mode
            self._save_state()
            self.logger.info(f"Project mode set to: {mode}")

    def _save_state(self):
        """Saves state with exclusive file locking."""
        with open(self.state_file, 'w') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            json.dump(self.state, f, indent=2)
            fcntl.flock(f, fcntl.LOCK_UN)

    def _generate_checksum(self, content):
        if isinstance(content, str):
            content = content.encode('utf-8')
        return hashlib.sha256(content).hexdigest()

    def _write_sidecar(self, file_path, checksum):
        """[HARDENED v3.6.2] Writes a physical .sha256 sidecar file."""
        sidecar_path = Path(str(file_path) + ".sha256")
        with open(sidecar_path, 'w') as f:
            f.write(checksum)
        self.logger.debug(f"Sidecar created: {sidecar_path.name}")

    def _verify_sidecar(self, file_path):
        """[HARDENED v3.6.2] Verifies the physical .sha256 sidecar file."""
        sidecar_path = Path(str(file_path) + ".sha256")
        if not sidecar_path.exists():
            return False, "Missing sidecar file"
        
        with open(file_path, 'rb') as f:
            current_checksum = self._generate_checksum(f.read())
        
        with open(sidecar_path, 'r') as f:
            stored_checksum = f.read().strip()
            
        if current_checksum == stored_checksum:
            return True, "Integrity verified"
        return False, "Tampered sidecar/content mismatch"

    def check_human_approval(self, phase):
        """[HARDENED GATE] Physically verifies if the phase has been APPROVED by Human Expert."""
        if not self.approval_history_file.exists():
            return False, f"🚨 PHASE LOCKED: No approval history found. Human 'approve' required."
        
        try:
            with open(self.approval_history_file, "r") as f:
                history = json.load(f)
                # [V3.7.6-FIX] Strict status check: MUST be 'APPROVED'
                approved = any(entry.get("phase") == phase and entry.get("status") == "APPROVED" for entry in history)
                
                if approved:
                    return True, f"Phase {phase} is approved."
                return False, f"🚨 PHASE LOCKED: Phase '{phase}' has not been approved by human expert."
        except Exception as e:
            return False, f"🚨 Approval Check Error: {e}"

    def validate_incremental_readiness(self):
        """[V3.7.4-SOP] Ensures 'Discovery First' for Incremental projects."""
        if self.state.get("project_mode") != "incremental":
            return True, "Standard mode: no discovery required."
            
        discovery_report = self.project_workspace_root / "docs/reviews/legacy_code_anatomy.md"
        if not discovery_report.exists():
            return False, "🚨 SOP VIOLATION: Incremental projects require 'Discovery First'. Run SA discovery task to produce 'legacy_code_anatomy.md' before analysis."
        
        return True, str(discovery_report)

    def submit_artifact(self, artifact_type, file_path, creator):
        """Registers and moves an artifact to Staging with fingerprinting."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Artifact missing: {file_path}")

        with open(file_path, 'rb') as f:
            content = f.read()
        checksum = self._generate_checksum(content)

        staging_path = self.project_staging_dir / file_path.name
        with open(staging_path, 'wb') as dst:
            dst.write(content)

        # [V3.6.2] Add sidecar to Staging
        self._write_sidecar(staging_path, checksum)

        self.state["artifacts"][file_path.name] = {
            "type": artifact_type,
            "creator": creator,
            "status": "PENDING_REVIEW",
            "submitted_at": datetime.datetime.utcnow().isoformat(),
            "staging_path": str(staging_path),
            "checksum": checksum
        }
        self._save_state()
        self.logger.info(f"Artifact Staged: {file_path.name} ({artifact_type}) [FINGERPRINT: {checksum[:8]}]")
        return staging_path

    def approve_artifact(self, file_name, reviewer):
        """[GATE v3.6.1] Deep Validation & Promotion to Baseline."""
        if file_name not in self.state["artifacts"]:
            return False, f"Artifact '{file_name}' not found."

        artifact = self.state["artifacts"][file_name]
        
        # [V3.7.4-HOTFIX] Enforce Incremental Readiness Gate
        # Allow the discovery report itself to pass, otherwise deadlocked.
        if "legacy_code_anatomy" not in file_name:
            ready, ready_msg = self.validate_incremental_readiness()
            if not ready:
                return False, f"🚨 INCREMENTAL GATE: {ready_msg}"
        
        # 1. [MODE_SENSITIVE] Traceability Check (Machine Lock)
        if artifact["type"] in ["design", "src"]:
            # Find the latest requirement
            req_file = next((n for n, a in self.state["artifacts"].items() if a["type"] == "requirements"), None)
            
            if req_file:
                # Determine Audit Target (Manifest for Incremental, Source for Standard)
                audit_target_path = self.project_staging_dir / file_name
                
                if self.state.get("project_mode") == "incremental" and artifact["type"] == "src":
                    manifest_file = next((n for n, a in self.state["artifacts"].items() if a["type"] == "manifest"), None)
                    if manifest_file:
                        audit_target_path = self.project_staging_dir / manifest_file
                        self.logger.info(f"Using Manifest for ID Audit: {manifest_file}")
                
                auditor = AuditEngine()
                success, missing = auditor.verify_traceability(
                    str(self.project_staging_dir / req_file), 
                    str(audit_target_path)
                )
                if not success:
                    return False, f"🚨 TRACEABILITY FAILED: Missing IDs {missing}"
        
        # 2. QA Check (Physical Evidence Lock)
        if artifact["type"] in ["src"]:
            qa_reports = [n for n, a in self.state["artifacts"].items() if a["type"] == "review" and "qa" in n.lower()]
            if not qa_reports:
                return False, f"🚨 QA BLOCKED: No QA report found for {file_name}."

        # 3. Integrity Check
        # [V3.6.2] Enforce physical sidecar verification
        sidecar_ok, sidecar_msg = self._verify_sidecar(artifact["staging_path"])
        if not sidecar_ok:
            return False, f"🚨 INTEGRITY BLOCKED: {sidecar_msg} ({file_name})"

        with open(artifact["staging_path"], 'rb') as f:
            if self._generate_checksum(f.read()) != artifact["checksum"]:
                return False, f"🚨 CORRUPTION: Checksum mismatch with state ledger."

        # 4. Promotion (Physical Move)
        folder_map = {
            "requirements": "docs/specs", 
            "design": "docs/design", 
            "src": str(self.src_root.relative_to(self.project_workspace_root)), 
            "tests": "tests", 
            "review": "docs/reviews",
            "manifest": "docs/reviews"
        }
        # Use str for map key if needed, or handle Path objects
        target_dir_rel = folder_map.get(artifact["type"], "docs")
        target_dir = self.project_workspace_root / target_dir_rel
        target_dir.mkdir(parents=True, exist_ok=True)
        
        target_path = target_dir / file_name
        with open(artifact["staging_path"], 'rb') as src, open(target_path, 'wb') as dst:
            dst.write(src.read())
        
        # [V3.6.2] Also promote the sidecar to baseline for long-term provenance
        self._write_sidecar(target_path, artifact["checksum"])

        artifact["status"] = "APPROVED"
        self._save_state()
        return True, str(target_path)

    def _sync_to_cloud(self, commit_msg):
        """[V3.7.5-GITOPS] Auto-sync promoted artifacts to remote repository."""
        try:
            # 1. Check if git repo exists
            if not (self.project_workspace_root / ".git").exists():
                self.logger.warning("No .git repo found. Skipping cloud sync.")
                return False, "Skipped (Not a git repo)"

            # 2. Stage all changes (including deletions if any)
            subprocess.run(["git", "add", "."], cwd=self.project_workspace_root, check=True, capture_output=True)
            
            # 3. Commit
            # Use --allow-empty to avoid errors if only metadata changed
            timestamp = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            full_msg = f"feat(vrt): {commit_msg} [Auto-Promote]\n\nSynced at {timestamp} by VRT Manager."
            subprocess.run(["git", "commit", "-m", full_msg, "--allow-empty"], cwd=self.project_workspace_root, check=True, capture_output=True)
            
            # 4. Push with simple retry
            # Try push; if fails, maybe pull --rebase and push again? 
            # For safety in automation, we'll try direct push and log error if conflict.
            # We assume single-agent linearity for now.
            res = subprocess.run(["git", "push"], cwd=self.project_workspace_root, capture_output=True, text=True)
            
            if res.returncode == 0:
                self.logger.info(f"Git Push Success: {commit_msg}")
                return True, "Synced to Cloud ☁️"
            else:
                self.logger.error(f"Git Push Failed: {res.stderr}")
                return False, f"Push Failed: {res.stderr.strip()}"

        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.decode() if e.stderr else str(e)
            self.logger.error(f"Git Operation Failed: {err_msg}")
            return False, f"Git Error: {err_msg}"
        except Exception as e:
            self.logger.error(f"Unexpected Sync Error: {e}")
            return False, f"Sync Error: {e}"

    def promote_all_verified(self, reviewer):
        """Batch promotes all pending artifacts in Staging and syncs to Cloud."""
        pending = [n for n, a in self.state["artifacts"].items() if a["status"] == "PENDING_REVIEW"]
        if not pending:
            return []

        results = []
        promoted_files = []
        
        for f in pending:
            success, msg = self.approve_artifact(f, reviewer)
            results.append({"file": f, "success": success, "message": msg})
            if success:
                promoted_files.append(f)
        
        # [V3.7.5] Trigger Cloud Sync if any files were promoted
        if promoted_files:
            summary = f"Promoted {len(promoted_files)} artifacts: {', '.join(promoted_files[:3])}..."
            sync_ok, sync_msg = self._sync_to_cloud(summary)
            # Append sync result to the last item or as a separate log
            results.append({"file": "CLOUD_SYNC", "success": sync_ok, "message": sync_msg})
            
        return results
