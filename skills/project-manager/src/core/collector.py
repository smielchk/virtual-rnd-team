#!/usr/bin/env python3
import json
import logging
from pathlib import Path

class ArtifactCollector:
    """
    Automates extraction of deliverables to project-isolated staging.
    """
    def __init__(self, workspace_root, workflow_mgr):
        self.workspace_root = Path(workspace_root)
        self.wm = workflow_mgr # Injected WorkflowManager already knows its project_id
        self.logger = logging.getLogger(__name__)

    def direct_stage(self, filename, content, artifact_type, creator):
        """
        Writes content to a temp file and stages it via the WorkflowManager.
        This handles physical isolation automatically.
        """
        temp_path = self.workspace_root / f"temp_{filename}"
        with open(temp_path, "w") as f:
            f.write(content)
        
        try:
            staging_path = self.wm.submit_artifact(artifact_type, temp_path, creator)
            return staging_path
        finally:
            if temp_path.exists():
                temp_path.unlink()
