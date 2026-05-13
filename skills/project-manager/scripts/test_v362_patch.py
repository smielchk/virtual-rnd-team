import sys
import os
from pathlib import Path

# Setup path
sys.path.append("/home/rancle/.openclaw/workspace/skills/project-manager")

from src.core.workflow import WorkflowManager
from src.core.healer import SelfHealer

def test_v362_sidecars():
    project_id = "test_hardening_v362"
    wm = WorkflowManager(project_id=project_id)
    
    # Test file creation
    test_file = wm.project_workspace_root / "test_artifact.txt"
    with open(test_file, "w") as f:
        f.write("Hardening check content")
    
    print(f"--- Submitting artifact to {project_id} ---")
    staged_path = wm.submit_artifact("src", test_file, "OldK")
    
    # Check if sidecar exists
    sidecar = Path(str(staged_path) + ".sha256")
    if sidecar.exists():
        print(f"✅ Success: Staging sidecar created: {sidecar.name}")
    else:
        print("❌ Failure: Staging sidecar missing")
        return False
        
    # Test Healing
    print("--- Testing Healer recovery ---")
    os.remove(sidecar)
    print("Sidecar deleted manually.")
    
    healer = SelfHealer(wm.project_workspace_root)
    healer.heal(workflow_manager=wm)
    
    if sidecar.exists():
        print(f"✅ Success: Healer restored missing sidecar.")
    else:
        print("❌ Failure: Healer failed to restore sidecar")
        return False

    return True

if __name__ == "__main__":
    if test_v362_sidecars():
        print("\n[RESULT] Workflow & Healer v3.6.2 Patch Verified.")
    else:
        print("\n[RESULT] Verification Failed.")
        sys.exit(1)
