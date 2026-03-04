import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.append(os.path.abspath("skills/project-manager"))
from src.core.workflow import WorkflowManager

def register_legacy_report():
    repo_id = "AgentEngine"
    wf = WorkflowManager(project_id=repo_id)
    
    # The file is already in .staging, but let's pretend it's a new submission to trigger hashing & state update
    # Actually, submit_artifact expects a source path. Since it's already in staging, we can point to it.
    # Wait, submit_artifact moves from source to staging. 
    # If source == staging target, shutil.move might fail.
    
    staging_file = wf.project_staging_dir / "design/incremental_design.md"
    if not staging_file.exists():
        print(f"Error: {staging_file} not found.")
        return

    # To be safe, we'll read content and re-submit it virtually
    with open(staging_file, 'rb') as f:
        content = f.read()
    
    # Manually inject into state to avoid file movement issues
    checksum = wf._generate_checksum(content)
    wf._write_sidecar(staging_file, checksum)
    
    wf.state["artifacts"]["incremental_design.md"] = {
        "type": "design",  # Mapping to docs/design
        "creator": "architect-agent",
        "status": "PENDING_REVIEW",
        "staging_path": str(staging_file),
        "checksum": checksum
    }
    wf._save_state()
    print(f"✅ Registered legacy_code_anatomy.md in state with checksum {checksum[:8]}")

if __name__ == "__main__":
    register_legacy_report()
