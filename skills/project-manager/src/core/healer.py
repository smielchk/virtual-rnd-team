#!/usr/bin/env python3
import os
import sys
import subprocess
import logging
from pathlib import Path
from dotenv import load_dotenv

# Path to the .env file in the skill directory
ENV_PATH = Path(__file__).parent.parent.parent / ".env"
load_dotenv(ENV_PATH)

class SelfHealer:
    """
    Ensures the project environment is ready for multi-agent orchestration.
    Automatically creates missing structures and checks critical dependencies.
    """
    def __init__(self, workspace_root):
        self.workspace_root = Path(workspace_root)
        self.logger = logging.getLogger(__name__)

    def heal(self, workflow_manager=None):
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
                # [V3.7.9-GITOPS] Inject .gitkeep to prevent git clean -fd from wiping empty baseline directories
                gitkeep_path = dir_path / ".gitkeep"
                with open(gitkeep_path, "w") as f:
                    f.write("")

        # 2. [V3.6.2] Missing Sidecar Recovery
        if workflow_manager and hasattr(workflow_manager, 'state'):
            self.logger.info("  [Audit] Verifying physical sidecar integrity...")
            for filename, artifact in workflow_manager.state.get("artifacts", {}).items():
                staging_path = Path(artifact.get("staging_path", ""))
                if staging_path.exists():
                    sidecar_path = Path(str(staging_path) + ".sha256")
                    if not sidecar_path.exists():
                        self.logger.info(f"  [Fix] Restoring missing sidecar for: {filename}")
                        workflow_manager._write_sidecar(staging_path, artifact["checksum"])

        self.logger.info("✅ Environment is now compliant and self-healed.")
        return True

if __name__ == "__main__":
    # Example usage for a specific project
    logging.basicConfig(level=logging.INFO)
    
    vrt_root = os.getenv("VRT_WORKSPACE_ROOT", "/home/rancle/.openclaw/workspace/virtual-rnd-team")
    default_path = os.path.join(vrt_root, "projects", "default")
    
    healer = SelfHealer(sys.argv[1] if len(sys.argv) > 1 else default_path)
    healer.heal()
