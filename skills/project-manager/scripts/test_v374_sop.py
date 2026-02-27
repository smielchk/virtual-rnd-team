import sys
from pathlib import Path

# Setup path
sys.path.append("/home/rancle/.openclaw/workspace/skills/project-manager")
from src.core.workflow import WorkflowManager

def test_v374_sop_gate():
    vrt_root = "/home/rancle/.openclaw/workspace/virtual-rnd-team"
    
    # 1. Test Standard Mode (Should PASS without report)
    print("--- Testing Standard Mode (Should PASS) ---")
    wm_std = WorkflowManager(project_id="test_std_gate")
    wm_std.state["project_mode"] = "standard"
    ok, msg = wm_std.validate_incremental_readiness()
    if ok:
        print(f"✅ Standard Mode correctly bypassed SOP gate: {msg}")
    else:
        print(f"❌ Standard Mode blocked unexpectedly: {msg}")
        return False

    # 2. Test Incremental Mode WITHOUT Report (Should FAIL)
    print("\n--- Testing Incremental Mode WITHOUT Report (Should FAIL) ---")
    wm_inc = WorkflowManager(project_id="test_inc_gate")
    wm_inc.state["project_mode"] = "incremental"
    ok, msg = wm_inc.validate_incremental_readiness()
    if not ok:
        print(f"✅ SOP Gate correctly blocked Incremental project: {msg}")
    else:
        print("❌ SOP Gate failed to block Incremental project without report.")
        return False

    # 3. Test Incremental Mode WITH Report (Should PASS)
    print("\n--- Testing Incremental Mode WITH Report (Should PASS) ---")
    report_path = wm_inc.project_workspace_root / "docs/reviews/legacy_code_anatomy.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w") as f:
        f.write("# Legacy Analysis")
    
    ok, msg = wm_inc.validate_incremental_readiness()
    if ok:
        print(f"✅ SOP Gate correctly passed Incremental project with report: {msg}")
    else:
        print(f"❌ SOP Gate blocked Incremental project despite report: {msg}")
        return False

    return True

if __name__ == "__main__":
    if test_v374_sop_gate():
        print("\n[RESULT] Workflow v3.7.4 SOP Gate Verified.")
    else:
        sys.exit(1)
