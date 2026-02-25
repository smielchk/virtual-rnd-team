#!/usr/bin/env python3
import os
import sys
import subprocess
import logging
from pathlib import Path

class SelfHealer:
    """
    Ensures the project environment is ready for multi-agent orchestration.
    Automatically creates missing structures and checks critical dependencies.
    """
    def __init__(self, workspace_root):
        self.workspace_root = Path(workspace_root)
        self.logger = logging.getLogger(__name__)

    def heal(self):
        self.logger.info("🛡️  Old K's Self-Healing Sequence Started...")
        
        # 1. Essential Directory Structure
        required_dirs = [
            "docs/requirements",
            "docs/architecture",
            "docs/api",
            "docs/qa",
            "docs/meetings",
            "docs/changelog",
            "src",
            "memory"
        ]
        
        for d in required_dirs:
            dir_path = self.workspace_root / d
            if not dir_path.exists():
                self.logger.info(f"  [Fix] Creating missing directory: {d}")
                dir_path.mkdir(parents=True, exist_ok=True)

        # 2. Critical Skill Data Directories (Internal)
        skill_internal_dirs = [
            "skills/project-manager/data/staging",
            "skills/project-manager/data/reports"
        ]
        for d in skill_internal_dirs:
            dir_path = self.workspace_root / d
            if not dir_path.exists():
                dir_path.mkdir(parents=True, exist_ok=True)

        # 3. Base Identity Files (Minimal fallback if missing)
        # We don't overwrite if they exist, but we ensure the agent isn't 'naked'
        fallback_files = {
            "IDENTITY.md": "# IDENTITY\nRole: Manager Old K\n",
            "SOUL.md": "# SOUL\nStyle: Strict and Professional\n",
            "USER.md": "# USER\nName: Dr. Duan\n"
        }
        
        for filename, content in fallback_files.items():
            file_path = self.workspace_root / filename
            if not file_path.exists():
                self.logger.warning(f"  [Alert] Missing {filename}! Creating minimal fallback.")
                with open(file_path, "w") as f:
                    f.write(content)

        # 4. Git Initialization (Context: many skills need git)
        git_dir = self.workspace_root / ".git"
        if not git_dir.exists():
            self.logger.info("  [Fix] Workspace is not a git repo. Initializing...")
            try:
                subprocess.run(["git", "init"], cwd=self.workspace_root, check=True, capture_output=True)
            except Exception as e:
                self.logger.error(f"  [Error] Failed to init git: {e}")

        self.logger.info("✅ Environment is now compliant and self-healed.")
        return True

if __name__ == "__main__":
    # Test run
    logging.basicConfig(level=logging.INFO)
    healer = SelfHealer("/home/rancle/.openclaw/workspace")
    healer.heal()
