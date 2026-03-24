#!/usr/bin/env python3
import os
import json
import logging
import hashlib
import fcntl
import sys
import subprocess
import time
import copy
from pathlib import Path
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv
from src.core.audit import AuditEngine
from src.core.session_monitor import SessionMonitor
from src.core.review_engine import ReviewEngine
from src.core.retry_dispatcher import RetryDispatcher
from src.utils.atomic_write import atomic_write_json, FileLock
from src.utils.utc_time import utc_now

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
        self.approval_history_file = self.project_workspace_root / ".staging/reviews/approval_history.json"
        self.review_history_dir = self.project_workspace_root / ".staging/reviews"
        self.review_history_dir.mkdir(parents=True, exist_ok=True)
        
        # [V3.7.8-HARDEN] Enforce .gitignore for .staging
        self._ensure_gitignore()
        
        # [Step 4] Initialize reliability modules
        self.session_monitor = SessionMonitor(str(self.project_workspace_root), self.logger)
        self.review_engine = ReviewEngine(self.logger)
        self.retry_dispatcher = RetryDispatcher(self.session_monitor, self.logger)
        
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
        """
        [REQ-004] 加载状态并进行数据迁移
        
        策略：
        1. 使用文件锁确保并发安全
        2. 如果文件损坏，使用默认值
        3. 自动迁移旧版本数据（补全缺失字段）
        """
        if self.state_file.exists():
            # 使用文件锁读取
            lock_path = str(self.state_file) + ".lock"
            lock_file = None
            
            try:
                lock_file = open(lock_path, 'w')
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_SH)
                
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    self.state = json.load(f)
                
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                lock_file.close()
                lock_file = None
                
            except Exception as e:
                self.logger.warning(f"加载状态失败（使用默认值）: {e}")
                self.state = self._get_default_state()
                
            finally:
                if lock_file:
                    try:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                        lock_file.close()
                    except Exception:
                        pass
            
            # [REQ-004 §4.7] 数据迁移：补全缺失字段
            self._migrate_state()
        else:
            # [V3.7.6-AUTO] Intelligent Mode Inference
            # If .git exists, it's likely an existing repo -> Incremental Mode
            inferred_mode = "standard"
            if (self.project_workspace_root / ".git").exists():
                inferred_mode = "incremental"
                self.logger.info(f"Existing git repo detected. Auto-setting mode to '{inferred_mode}'.")
            
            self.state = self._get_default_state(inferred_mode)
            # [V3.9.2-FIX] Explicitly write the skeleton to disk so it's visible
            self._save_state()
    
    def _get_default_state(self, mode: str = "standard") -> Dict:
        """
        [REQ-004] 获取默认状态结构
        
        Args:
            mode: 项目模式（"standard" 或 "incremental"）
            
        Returns:
            默认状态字典
        """
        return {
            "artifacts": {},
            "decisions": [],
            "version": "3.9.0+",
            "project_mode": mode,
            "current_phase": None,  # 首次阶段未设置
            "current_session_id": None,
            "checkpoints": [],
            # 以下为迁移/扩展占位：当前 advance_phase / submit_artifact 等路径未读写
            "phases": {},
            "sessions": {},
        }
    
    def _migrate_state(self):
        """
        [REQ-004 §4.7] 数据迁移：补全缺失字段
        
        在 _load_state() 中执行，静默自动补全缺失字段。
        """
        MIGRATION_DEFAULTS = {
            "project_mode": "standard",
            "current_phase": None,
            "current_session_id": None,
            "checkpoints": [],
            "phases": {},
            "sessions": {}
        }
        
        migrated = False
        for key, default in MIGRATION_DEFAULTS.items():
            if key not in self.state:
                self.state[key] = copy.deepcopy(default)
                self.logger.warning(f"[迁移] workflow_state.json 缺少字段 '{key}'，已初始化为默认值")
                migrated = True
        
        # 如果进行了迁移，立即保存（下次写入会持久化）
        if migrated:
            self.logger.info(f"[迁移] 数据迁移完成，将在下次保存时持久化")
    
    def _validate_advance_phase_params(self, new_phase: str, session_id: Optional[str], 
                                        context: Optional[Dict]) -> None:
        """
        [REQ-004 §4.3] 验证 advance_phase 参数
        
        Args:
            new_phase: 新阶段名称
            session_id: Session ID
            context: 上下文信息
            
        Raises:
            ValueError: 参数验证失败
        """
        # 验证 phase
        if not new_phase or not new_phase.strip():
            raise ValueError("phase 不能为空")
        
        # 验证 session_id
        if session_id is not None:
            if not session_id or not session_id.strip():
                raise ValueError("session_id cannot be empty")
            if len(session_id) > 1000:
                raise ValueError("session_id too long (max 1000 characters)")
        
        # 验证 context
        if context is not None:
            if not isinstance(context, dict):
                raise ValueError("context must be a dictionary")
            # 检查是否可序列化
            try:
                json.dumps(context)
            except (TypeError, ValueError) as e:
                raise ValueError(f"context is not JSON serializable: {e}")
    
    def _cleanup_checkpoints(self, max_count: int = 100, max_age_days: int = 30) -> None:
        """
        [REQ-004 §4.5] 清理旧的 checkpoint 记录
        
        策略：保留最近 N 条，删除超过 M 天的记录
        
        Args:
            max_count: 最多保留的 checkpoint 数量
            max_age_days: 保留的天数范围
        """
        if "checkpoints" not in self.state:
            return
        
        checkpoints = self.state["checkpoints"]
        if not checkpoints:
            return
        
        now = time.time()
        max_age_seconds = max_age_days * 24 * 3600
        # FORCE_ADVANCED 检查点延长保留（避免与「仅按天裁剪」冲突）
        force_extra_seconds = 60 * 24 * 3600

        def _within_age(cp: Dict) -> bool:
            ts = cp.get("timestamp", 0)
            age = now - ts
            if cp.get("status") == "FORCE_ADVANCED":
                return age < max_age_seconds + force_extra_seconds
            return age < max_age_seconds

        # 第一步：删除超过保留期的记录（强制推进类更久）
        within_age = [cp for cp in checkpoints if _within_age(cp)]
        
        # 第二步：保留最近 N 条
        result = within_age[-max_count:] if len(within_age) > max_count else within_age
        
        # 按时间排序（升序，最早的在前）
        result.sort(key=lambda x: x.get("timestamp", 0))
        
        # 更新 state
        if len(result) < len(checkpoints):
            removed_count = len(checkpoints) - len(result)
            self.logger.info(f"[REQ-004] 清理了 {removed_count} 个旧 checkpoint")
        
        self.state["checkpoints"] = result

    def set_project_mode(self, mode):
        """[MODE_SENSITIVE] Sets the project to 'standard' or 'incremental'."""
        if mode in ["standard", "incremental"]:
            self.state["project_mode"] = mode
            self._save_state()
            self.logger.info(f"Project mode set to: {mode}")

    def _save_state(self):
        """
        [REQ-004] 使用原子写入保存状态
        
        策略：
        1. 使用文件锁确保并发安全
        2. 使用 tempfile + os.rename 实现原子写入
        3. 失败时不破坏原有数据
        """
        try:
            # 使用原子写入（内部已包含文件锁）
            atomic_write_json(self.state_file, self.state, self.logger)
        except Exception as e:
            self.logger.error(f"保存状态失败: {e}")
            raise

    def _generate_checksum(self, content):
        if isinstance(content, str):
            content = content.encode('utf-8')
        return hashlib.sha256(content).hexdigest()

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

        # Baseline (post-promote) or physical staging (pre-promote) — same artifact, two coordinates
        name = "legacy_code_anatomy.md"
        candidates = [
            self.project_workspace_root / "docs/reviews" / name,
            self.project_staging_dir / "reviews" / name,
            self.project_staging_dir / name,
        ]
        for discovery_report in candidates:
            if discovery_report.exists():
                return True, str(discovery_report)

        return False, (
            "🚨 SOP VIOLATION: Incremental projects require 'Discovery First'. "
            "Run SA discovery task to produce 'legacy_code_anatomy.md' under "
            "`.staging/reviews/` or `docs/reviews/` before analysis."
        )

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

        self.state["artifacts"][file_path.name] = {
            "type": artifact_type,
            "creator": creator,
            "status": "PENDING_REVIEW",
            "submitted_at": utc_now().isoformat(),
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

        # Integrity Check (Memory-based Hash only, Sidecar deprecated)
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

            # 2. Stage all changes (including deletions if any)
            subprocess.run(["git", "add", "."], cwd=git_root, check=True, capture_output=True)
            
            # 3. Commit (Allow empty)
            timestamp = utc_now().strftime("%Y-%m-%d %H:%M UTC")
            full_msg = f"feat(vrt): {commit_msg} [Auto-Promote]\n\nSynced at {timestamp} by VRT Manager."
            commit_res = subprocess.run(["git", "commit", "-m", full_msg, "--allow-empty"], cwd=git_root, capture_output=True, text=True)
            if commit_res.returncode != 0 and "nothing to commit" not in commit_res.stdout:
                self.logger.error(f"Git Commit Failed: {commit_res.stderr}")
                return False, f"Sync Aborted (Commit Failed): {commit_res.stderr.strip()}"

            # 4. Safety Check: Pull after commit to avoid blocking unstaged changes
            self.logger.info("Executing Git Pull to ensure branch is up-to-date...")
            pull_res = subprocess.run(["git", "pull", "--rebase"], cwd=git_root, capture_output=True, text=True)
            if pull_res.returncode != 0:
                self.logger.error(f"Git Pull Failed: {pull_res.stderr}")
                return False, f"Sync Aborted (Pull Failed): {pull_res.stderr.strip()}"
            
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

    def promote_release(self, release_version, final=False):
        """
        [ATOMIC RELEASE v3.9.7-PHYSICAL] Batch promotes all artifacts from Staging to Baseline.
        final: If True, performs Scorched Earth cleanup of staging area.
        """
        # 1. Pre-flight Check: Git Status
        git_root = self.project_workspace_root
        if (git_root / ".git").exists():
            status_res = subprocess.run(["git", "status", "--porcelain"], cwd=git_root, capture_output=True, text=True)
            if status_res.stdout.strip():
                return False, "🚨 Release Aborted: Working directory not clean. Commit or stash changes first."

        # 2. Pre-flight Check: SA Peer Review Lock (Physical Check)
        # Skip peer review lock for non-final (e.g. requirement only) promotions
        if final:
            staging_src = self.project_staging_dir / "src"
            if staging_src.exists() and any(staging_src.iterdir()):
                reviews_dir = self.project_staging_dir / "reviews"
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

        # 3. Physical Promotion Map
        import shutil
        promoted = []
        
        promotion_map = {
            "specs": "docs/specs",
            "design": "docs/design",
            "src": str(self.src_root.relative_to(self.project_workspace_root)),
            "tests": "tests",
            "reviews": "docs/reviews"
        }

        try:
            # A. Promote mapped directories
            for stage_folder, target_rel in promotion_map.items():
                stage_path = self.project_staging_dir / stage_folder
                if stage_path.exists() and stage_path.is_dir() and any(stage_path.iterdir()):
                    target_dir = self.project_workspace_root / target_rel
                    target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(stage_path, target_dir, dirs_exist_ok=True)
                    self.logger.info(f"Promoted Directory: {stage_path} -> {target_dir}")
                    promoted.append(stage_folder)

            # B. Promote loose valid files in .staging root
            for file_path in self.project_staging_dir.iterdir():
                if file_path.is_file() and file_path.name not in [
                    "workflow_state.json",
                    "approval_history.json",
                    "session_registry.json",
                ] and not file_path.name.endswith(".sha256"):

                    # [V3.9.5-INTERNAL] Filter out internal VRT manifests from promotion
                    if file_path.name in ["design_manifest.md", "legacy_code_anatomy.md"]:
                        continue

                    # [V3.9.1-ROUTING] Route loose files correctly based on type
                    if file_path.name.startswith("traceability_manifest") or \
                       file_path.name.startswith("CR_") or \
                       file_path.name.endswith("_spec.md") or \
                       file_path.name.endswith("_design.md"):
                        target_dir = self.project_workspace_root / "docs/reviews"
                    else:
                        # Front-end configs (package.json, vite.config.ts, etc.) go to project root
                        target_dir = self.project_workspace_root
                    
                    target_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(file_path, target_dir / file_path.name)
                    self.logger.info(f"Promoted Loose File: {file_path} -> {target_dir}")
                    promoted.append(file_path.name)
            
            if not promoted:
                return False, "No staging artifacts found to promote."

            # 4. Sync to Cloud
            sync_msg = f"release(vrt): {release_version} including {', '.join(promoted)}"
            sync_ok, sync_msg = self._sync_to_cloud(sync_msg)
            
            if not sync_ok:
                raise Exception(f"Cloud Sync Failed: {sync_msg}")
            
            # 5. Conditional Clean-up [V3.9.7-PHASE_AWARE]
            if final:
                self.logger.info("🧹 Final Release Detected: Commencing full staging cleanup...")
                for stage_folder in promotion_map.keys():
                    stage_path = self.project_staging_dir / stage_folder
                    if stage_path.exists():
                        shutil.rmtree(stage_path)
                
                # [V3.9.3-SCORCHED_EARTH] Completely wipe staging root files
                for file_path in self.project_staging_dir.iterdir():
                    if file_path.is_file():
                        file_path.unlink()
            else:
                self.logger.info("ℹ️ Interim Promotion: Staging area preserved for subsequent phases.")
            
            return True, f"Released {len(promoted)} artifact groups to Baseline & Cloud."

        except Exception as e:
            self.logger.error(f"🚨 Release Failed: {e}")
            if (git_root / ".git").exists() and promoted:
                self.logger.warning("Attempting Git Reset to rollback physical changes...")
                subprocess.run(["git", "reset", "--hard"], cwd=git_root, capture_output=True)
                subprocess.run(["git", "clean", "-fd"], cwd=git_root, capture_output=True)
            return False, f"Release Failed & Rolled Back: {e}"
    
    # ============================================================
    # [Step 6] Workflow State Extension Methods
    # ============================================================
    
    def get_current_state(self) -> Dict:
        """
        获取当前工作流状态。
        
        Returns:
            {
                "current_phase": str | None,
                "current_session_id": str | None,
                "last_checkpoint": dict | None,
                "all_checkpoints": list
            }
        """
        # 确保 state 已加载
        if not hasattr(self, 'state'):
            self._load_state()
        
        checkpoints = self.state.get("checkpoints", [])
        last_checkpoint = checkpoints[-1] if checkpoints else None
        
        return {
            "current_phase": self.state.get("current_phase"),
            "current_session_id": self.state.get("current_session_id"),
            "last_checkpoint": last_checkpoint,
            "all_checkpoints": checkpoints
        }
    
    def recover_state(self) -> Dict:
        """
        状态恢复：根据当前状态决定恢复策略。
        
        Returns:
            {
                "action": "START_FRESH" | "CONTINUE_WAITING" | "MANUAL_INTERVENTION",
                "phase": str | None,
                "session_id": str | None,
                "detail": str
            }
        """
        current_state = self.get_current_state()
        current_phase = current_state["current_phase"]
        current_session_id = current_state["current_session_id"]
        
        # 情况 1: 没有活跃的 session，从头开始
        if not current_session_id:
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": None,
                "detail": "没有活跃的 session，从当前阶段开始" + (f"（{current_phase}）" if current_phase else "（从头开始）")
            }
        
        # 情况 2: 检查 session 是否仍在运行
        session = self.session_monitor.get_session(current_session_id)
        
        if session is None:
            # Session 不在 registry 中，视为丢失
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已丢失，需要重新派发"
            }
        
        session_status = session.get("status")
        
        if session_status in ["SPAWNED", "RUNNING"]:
            # Session 仍在运行，继续等待
            return {
                "action": "CONTINUE_WAITING",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 仍在运行，继续等待"
            }
        
        if session_status == "STUCK":
            # Session 卡住，需要人工介入
            return {
                "action": "MANUAL_INTERVENTION",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已卡住，需要人工介入"
            }
        
        if session_status == "FAILED":
            # Session 失败，检查是否可重试
            can_retry, _ = self.retry_dispatcher.should_retry(current_session_id)
            if can_retry:
                return {
                    "action": "START_FRESH",
                    "phase": current_phase,
                    "session_id": current_session_id,
                    "detail": f"Session {current_session_id} 已失败，需要重新派发（可重试）"
                }
            else:
                return {
                    "action": "MANUAL_INTERVENTION",
                    "phase": current_phase,
                    "session_id": current_session_id,
                    "detail": f"Session {current_session_id} 已失败且重试次数用尽，需要人工介入"
                }
        
        if session_status == "COMPLETED":
            # Session 已完成，但没有推进到下一阶段（可能是中断了）
            return {
                "action": "START_FRESH",
                "phase": current_phase,
                "session_id": current_session_id,
                "detail": f"Session {current_session_id} 已完成，继续下一阶段"
            }
        
        # 默认：从头开始
        return {
            "action": "START_FRESH",
            "phase": current_phase,
            "session_id": current_session_id,
            "detail": "未知状态，从头开始"
        }
    
    def advance_phase(self, new_phase: str, session_id: Optional[str] = None,
                      artifacts: Optional[List[str]] = None, 
                      review_result = None,
                      force: bool = False,
                      force_reason: Optional[str] = None,
                      context: Optional[Dict[str, Any]] = None) -> Dict:
        """
        推进到新阶段，并写入 checkpoint。
        
        Args:
            new_phase: 新阶段名称
            session_id: 当前 session ID（可选）
            artifacts: 产出物列表（可选）
            review_result: 审核结果对象，需要有 score 和 recommendation 属性（可选）
            force: 是否强制推进（跳过阶段转换验证）
            force_reason: 强制推进的原因（配合 force 使用）
        
        Returns:
            更新后的 state
            
        Raises:
            ValueError: 阶段转换非法且未使用 force 参数
        """
        # 确保 state 已加载
        if not hasattr(self, 'state'):
            self._load_state()
        
        # [REQ-004 §4.3] 字段验证
        if hasattr(self, '_validate_advance_phase_params'):
            self._validate_advance_phase_params(new_phase, session_id, context)
        
        # 获取当前阶段（推进前）
        old_phase = self.state.get("current_phase")
        
        # [REQ-003] 阶段转换验证（除非使用 --force）
        PHASE_ORDER = ["discovery", "requirement", "architect", "code", "review", "approve", "merge"]
        
        if new_phase not in PHASE_ORDER:
            raise ValueError(f"无效的阶段名称: {new_phase}。有效阶段: {', '.join(PHASE_ORDER)}")
        
        if not force:
            # 验证阶段转换
            if old_phase is None:
                # 首次设置阶段，允许设置为任意阶段
                pass
            else:
                if old_phase not in PHASE_ORDER:
                    raise ValueError(
                        f"当前阶段 '{old_phase}' 无效，请检查 workflow_state.json"
                    )
                old_idx = PHASE_ORDER.index(old_phase)
                new_idx = PHASE_ORDER.index(new_phase)

                # 不允许回退
                if new_idx < old_idx:
                    raise ValueError(
                        f"不允许回退到已完成阶段 '{new_phase}'（当前阶段: '{old_phase}'）。"
                        f"如需回退，请使用 --force 参数并说明原因。"
                    )

                # 不允许跳过（只能推进到下一阶段）
                if new_idx > old_idx + 1:
                    skipped_phases = PHASE_ORDER[old_idx + 1:new_idx]
                    raise ValueError(
                        f"不允许跳过中间阶段: {', '.join(skipped_phases)}。"
                        f"如需跳过，请使用 --force 参数并说明原因。"
                    )
        
        # 更新当前阶段和 session
        self.state["current_phase"] = new_phase
        self.state["current_session_id"] = session_id
        
        # [REQ-004 §4.2] 创建 checkpoint（每次推进都创建）
        checkpoint = {
            "checkpoint_id": f"cp_{utc_now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(4).hex()}",
            "phase": old_phase,  # 从哪个阶段推进而来（None 表示首次设置）
            "new_phase": new_phase,
            "timestamp": time.time(),
            "session_id": session_id,
            "context": context or {},
            "artifacts": artifacts or []
        }
        
        # 如果有 review_result，添加审核信息
        if review_result is not None:
            checkpoint["status"] = "APPROVED"
            checkpoint["reviewScore"] = getattr(review_result, "score", None)
            checkpoint["reviewRecommendation"] = getattr(review_result, "recommendation", None)
            checkpoint["approvedAt"] = utc_now().isoformat() + "Z"
        
        # [REQ-003] 如果使用 --force，记录原因
        if force and force_reason:
            checkpoint["status"] = "FORCE_ADVANCED"
            checkpoint["forceReason"] = force_reason
            checkpoint["forcedAt"] = utc_now().isoformat() + "Z"
        
        # 确保 checkpoints 列表存在
        if "checkpoints" not in self.state:
            self.state["checkpoints"] = []
        
        # 添加 checkpoint
        self.state["checkpoints"].append(checkpoint)
        
        # [REQ-004 §4.5] Checkpoint 清理策略
        if hasattr(self, '_cleanup_checkpoints'):
            self._cleanup_checkpoints()
        
        self.logger.info(
            f"[REQ-004] Checkpoint created: {old_phase} -> {new_phase} "
            f"(checkpoint_id={checkpoint['checkpoint_id']})"
        )
        
        # 保存状态
        self._save_state()
        
        self.logger.info(f"Phase advanced: {old_phase} -> {new_phase}")
        
        return self.state
