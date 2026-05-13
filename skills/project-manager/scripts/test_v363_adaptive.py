import sys
import os
from pathlib import Path
import shutil

# Setup path
sys.path.append("/home/rancle/.openclaw/workspace/skills/project-manager")

from src.core.workflow import WorkflowManager

def test_v363_adaptive_src():
    vrt_root = "/home/rancle/.openclaw/workspace/virtual-rnd-team"
    project_id = "test_non_standard_v363"
    project_path = Path(vrt_root) / "projects" / project_id
    
    # Clean up
    if project_path.exists():
        shutil.rmtree(project_path)
    
    # 1. Create a non-standard project (No src dir, just lib/)
    project_path.mkdir(parents=True)
    lib_dir = project_path / "lib"
    lib_dir.mkdir()
    with open(lib_dir / "old_tool.py", "w") as f:
        f.write("# Old tool code")
    
    print(f"--- Initializing Adaptive WM for {project_id} ---")
    wm = WorkflowManager(project_id=project_id)
    
    # Check if src_root correctly falls back to project root
    if wm.src_root == project_path:
        print("✅ Success: src_root correctly fell back to project root.")
    else:
        print(f"❌ Failure: src_root is {wm.src_root}, expected {project_path}")
        return False
        
    # 2. Test Promotion to Root-based source
    test_file = wm.project_staging_dir / "new_core.py"
    with open(test_file, "w") as f:
        f.write("# New core implementation")
    
    # Manually register in state for test
    wm.state["artifacts"]["new_core.py"] = {
        "type": "src",
        "status": "PENDING_REVIEW",
        "staging_path": str(test_file),
        "checksum": wm._generate_checksum("# New core implementation")
    }
    wm._save_state()
    
    # Mock sidecar for v3.6.2 compliance
    wm._write_sidecar(test_file, wm.state["artifacts"]["new_core.py"]["checksum"])
    
    # Mock QA report for v3.6.1 compliance
    qa_report = wm.project_staging_dir / "qa_new_core.md"
    with open(qa_report, "w") as f:
        f.write("QA PASS")
    wm.submit_artifact("review", qa_report, "Tester")
    
    print("--- Testing Promotion to Root-based source ---")
    success, target_path = wm.approve_artifact("new_core.py", "OldK")
    
    expected_path = project_path / "new_core.py"
    if success and Path(target_path) == expected_path and expected_path.exists():
        print(f"✅ Success: New file promoted to project root: {target_path}")
    else:
        print(f"❌ Failure: Promotion failed or path incorrect. Path: {target_path}")
        return False

    return True

if __name__ == "__main__":
    if test_v363_adaptive_src():
        print("\n[RESULT] Workflow v3.6.3 Adaptive Source Patch Verified.")
    else:
        print("\n[RESULT] Verification Failed.")
        sys.exit(1)
