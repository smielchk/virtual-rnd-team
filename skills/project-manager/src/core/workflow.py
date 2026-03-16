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
        
        # [V3.7.8-HARDEN] Enforce .gitignore for .staging
        self._ensure_gitignore()
        
        self._load_state()

    def _ensure_gitignore(self):
        """[HARDENED v3.8.2] Physically ensures .staging/ and *.sha256 are ignored by git."""
        gitignore_path = self.project_workspace_root / ".gitignore"
        ignore_entries = [".staging/", "*.sha256"]
        
        try:
            if not gitignore_path.exists():
                with open(gitignore_path, "w") as f:
                    f.write("\n".join(ignore_entries) + "\n")
                self.logger.info(f"Created .gitignore with {ignore_entries}")
            else:
                with open(gitignore_path, "r+") as f:
                    content = f.read()
                    updated = False
                    for entry in ignore_entries:
                        if entry not in content:
                            # Add newline if needed
                            if not content.endswith("\n"):
                                f.write("\n")
                                content += "\n"
                            f.write(f"{entry}\n")
                            content += f"{entry}\n"
                            updated = True
                    if updated:
                        self.logger.info(f"Updated .gitignore with missing entries from {ignore_entries}")
        except Exception as e:
            self.logger.warning(f"Failed to update .gitignore: {e}")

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
        """
        [GATE v3.7.7] Phase-Aware Approval.
        - Requirements: Approve & Promote immediately (Base of Truth).
        - Design/Code/Test: Approve ONLY (Keep in Staging until Release).
        """
        if file_name not in self.state["artifacts"]:
            return False, f"Artifact '{file_name}' not found."

        artifact = self.state["artifacts"][file_name]
        artifact_type = artifact["type"]
        
        # [V3.7.4-HOTFIX] Enforce Incremental Readiness Gate
        if "legacy_code_anatomy" not in file_name:
            ready, ready_msg = self.validate_incremental_readiness()
            if not ready:
                return False, f"🚨 INCREMENTAL GATE: {ready_msg}"
        
        # 1. Traceability & Integrity Checks (Same as before)
        # ... (Traceability Logic) ...
        if artifact_type in ["design", "src"]:
            req_file = next((n for n, a in self.state["artifacts"].items() if a["type"] == "requirements"), None)
            if req_file:
                audit_target_path = self.project_staging_dir / file_name
                if self.state.get("project_mode") == "incremental" and artifact_type == "src":
                    manifest_file = next((n for n, a in self.state["artifacts"].items() if a["type"] == "manifest"), None)
                    if manifest_file:
                        audit_target_path = self.project_staging_dir / manifest_file
                
                auditor = AuditEngine()
                success, missing = auditor.verify_traceability(str(self.project_staging_dir / req_file), str(audit_target_path))
                if not success:
                    return False, f"🚨 TRACEABILITY FAILED: Missing IDs {missing}"

        # Integrity Check
        sidecar_ok, sidecar_msg = self._verify_sidecar(artifact["staging_path"])
        if not sidecar_ok:
            return False, f"🚨 INTEGRITY BLOCKED: {sidecar_msg}"

        with open(artifact["staging_path"], 'rb') as f:
            if self._generate_checksum(f.read()) != artifact["checksum"]:
                return False, f"🚨 CORRUPTION: Checksum mismatch."

        # 2. Phase-Aware Promotion Logic [NEW]
        # Only Requirements are promoted immediately upon approval.
        # Everything else waits for 'promote_release'.
        if artifact_type in ["requirements", "spec"]:
            folder_map = {"requirements": "docs/specs", "spec": "docs/specs"}
            target_dir = self.project_workspace_root / folder_map[artifact_type]
            target_dir.mkdir(parents=True, exist_ok=True)
            
            target_path = target_dir / file_name
            with open(artifact["staging_path"], 'rb') as src, open(target_path, 'wb') as dst:
                dst.write(src.read())
            self._write_sidecar(target_path, artifact["checksum"])
            
            msg = f"Approved & Promoted to {target_dir}"
        else:
            # For Design, Code, Tests: Just mark as APPROVED, keep in Staging.
            msg = f"Approved (Held in Staging for Release)"

        artifact["status"] = "APPROVED"
        self._save_state()
        return True, msg

    def _sync_to_cloud(self, commit_msg):
        """[V3.7.5-GITOPS] Auto-sync promoted artifacts to remote repository."""
        try:
            # 1. Check if git repo exists
            git_root = self.project_workspace_root
            if not (git_root / ".git").exists():
                self.logger.warning("No .git repo found. Skipping cloud sync.")
                return False, "Skipped (Not a git repo)"

            # 2. Safety Check: Pull before Push
            self.logger.info("Executing Git Pull to ensure branch is up-to-date...")
            pull_res = subprocess.run(["git", "pull", "--rebase"], cwd=git_root, capture_output=True, text=True)
            if pull_res.returncode != 0:
                self.logger.error(f"Git Pull Failed: {pull_res.stderr}")
                return False, f"Sync Aborted (Pull Failed): {pull_res.stderr.strip()}"

            # 3. Stage all changes (including deletions if any)
            subprocess.run(["git", "add", "."], cwd=git_root, check=True, capture_output=True)
            
            # 4. Commit (Allow empty)
            timestamp = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
            full_msg = f"feat(vrt): {commit_msg} [Auto-Promote]\n\nSynced at {timestamp} by VRT Manager."
            commit_res = subprocess.run(["git", "commit", "-m", full_msg, "--allow-empty"], cwd=git_root, capture_output=True, text=True)
            if commit_res.returncode != 0:
                self.logger.error(f"Git Commit Failed: {commit_res.stderr}")
                return False, f"Sync Aborted (Commit Failed): {commit_res.stderr.strip()}"
            
            # 5. Push with simple retry
            push_res = subprocess.run(["git", "push"], cwd=git_root, capture_output=True, text=True)
            
            if push_res.returncode == 0:
                self.logger.info(f"Git Push Success: {commit_msg}")
                return True, "Synced to Cloud ☁️"
            else:
                self.logger.error(f"Git Push Failed: {push_res.stderr}")
                return False, f"Push Failed: {push_res.stderr.strip()}"

        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.decode() if e.stderr else str(e)
            self.logger.error(f"Git Operation Failed: {err_msg}")
            return False, f"Git Error: {err_msg}"
        except Exception as e:
            self.logger.error(f"Unexpected Sync Error: {e}")
            return False, f"Sync Error: {e}"

    def promote_release(self, release_version):
        """
        [ATOMIC RELEASE v3.7.8-STABLE] Batch promotes all APPROVED artifacts (Design+Code+Test) to Baseline.
        Optimized for directory handling and transaction safety.
        """
        approved_pending_promotion = [
            n for n, a in self.state["artifacts"].items() 
            if a["status"] == "APPROVED" and a["type"] != "requirements"
        ]
        
        if not approved_pending_promotion:
            return False, "No approved artifacts pending promotion."

        # 1. Pre-flight Check: Git Status
        git_root = self.project_workspace_root
        if (git_root / ".git").exists():
            status_res = subprocess.run(["git", "status", "--porcelain"], cwd=git_root, capture_output=True, text=True)
            if status_res.stdout.strip():
                return False, "🚨 Release Aborted: Working directory not clean. Commit or stash changes first."

        # 2. Pre-flight Check: SA Peer Review Lock (v3.8.0 Decoupled Traceability)
        has_src = any(self.state["artifacts"][n].get("type") == "src" for n in approved_pending_promotion)
        if has_src:
            reviews_dir = self.project_workspace_root / ".staging" / "reviews"
            sa_approved = False
            if reviews_dir.exists() and reviews_dir.is_dir():
                for review_file in reviews_dir.glob("*.md"):
                    try:
                        with open(review_file, "r", encoding="utf-8") as f:
                            if "[SA_APPROVED]" in f.read():
                                sa_approved = True
                                break
                    except Exception:
                        pass
            
            if not sa_approved:
                return False, "🚨 Release Aborted [Promotion Lock]: Missing [SA_APPROVED] physical signature in .staging/reviews/ reports. SA must cross-reference Manifest and Code!"

        folder_map = {
            "design": "docs/design", 
            "src": str(self.src_root.relative_to(self.project_workspace_root)), 
            "tests": "tests", 
            "review": "docs/reviews",
            "qa": "docs/reviews",
            "report": "docs/reviews",
            "spec": "docs/specs",
            "requirements": "docs/specs",
            "manifest": "docs/reviews"
        }

        import shutil
        promoted = []

        try:
            for file_name in approved_pending_promotion:
                artifact = self.state["artifacts"][file_name]
                staging_path = Path(artifact["staging_path"])
                
                target_dir_rel = folder_map.get(artifact["type"], "docs")
                target_dir = self.project_workspace_root / target_dir_rel
                target_dir.mkdir(parents=True, exist_ok=True)
                
                # [FIX] Robust Directory Handling
                if staging_path.is_dir():
                    # Directory promotion (e.g. src/ -> src/)
                    # Use dirs_exist_ok=True to merge contents
                    shutil.copytree(staging_path, target_dir, dirs_exist_ok=True)
                    self.logger.info(f"Promoted Directory: {staging_path} -> {target_dir}")
                else:
                    # File promotion
                    target_path = target_dir / file_name
                    shutil.copy2(staging_path, target_path)
                    self._write_sidecar(target_path, artifact["checksum"])
                    self.logger.info(f"Promoted File: {staging_path} -> {target_path}")
                
                promoted.append(file_name)

            # 2. Sync to Cloud (The Transaction Commit)
            # Use 'release(vrt): ...' to follow semantic release convention
            sync_msg = f"release(vrt): {release_version} including {', '.join(promoted)}"
            
            # _sync_to_cloud returns (bool, msg)
            sync_ok, sync_msg = self._sync_to_cloud(sync_msg)
            
            if not sync_ok:
                raise Exception(f"Cloud Sync Failed: {sync_msg}")
            
            return True, f"Released {len(promoted)} artifacts to Baseline & Cloud."

        except Exception as e:
            self.logger.error(f"🚨 Release Failed: {e}")
            # Attempt basic rollback if git is available and we dirtied it
            if (git_root / ".git").exists() and promoted:
                self.logger.warning("Attempting Git Reset to rollback physical changes...")
                subprocess.run(["git", "reset", "--hard"], cwd=git_root, capture_output=True)
                subprocess.run(["git", "clean", "-fd"], cwd=git_root, capture_output=True)
            return False, f"Release Failed & Rolled Back: {e}"
