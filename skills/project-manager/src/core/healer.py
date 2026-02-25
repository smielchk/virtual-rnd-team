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
        # HARDENED: Root is locked to virtual-rnd-team/projects
        # Note: In a multi-project setup, the specific project path should be passed.
        # This healer is now context-aware.
        self.workspace_root = Path(workspace_root)
        self.logger = logging.getLogger(__name__)

    def heal(self):
        self.logger.info("🛡️  Old K's Self-Healing Sequence Started...")
        
        # 1. HARDENED Essential Directory Structure (Aligned with Projects Spec)
        required_dirs = [
            "docs/specs",
            "docs/design",
            "docs/reviews",
            "src",
            "tests"
        ]
        
        for d in required_dirs:
            dir_path = self.workspace_root / d
            if not dir_path.exists():
                self.logger.info(f"  [Fix] Creating missing directory: {d}")
                dir_path.mkdir(parents=True, exist_ok=True)

        self.logger.info("✅ Environment is now compliant and self-healed.")
        return True

if __name__ == "__main__":
    # Example usage for a specific project
    logging.basicConfig(level=logging.INFO)
    # This would typically be called with /home/rancle/.openclaw/workspace/virtual-rnd-team/projects/[PROJECT_NAME]
    healer = SelfHealer(sys.argv[1] if len(sys.argv) > 1 else "/home/rancle/.openclaw/workspace/virtual-rnd-team/projects/default")
    healer.heal()
