import os
import re
import logging
import subprocess
from pathlib import Path

class AuditEngine:
    """
    Physical Traceability Scanner (v3.8.0-DiffAware).
    Industrial-grade audit with Diff-Awareness and Legacy Grace Period.
    Supports Greenfield, Native-Incremental, and Non-Standard-Incremental.
    """
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        # [v3.5.1] Original Pattern: [REQ_TYPE_ID] -> [v3.7.8] Support underscores in FEATURE: [REQ_[FEATURE]_001]
        self.id_pattern = re.compile(r'\[(REQ_[A-Z0-9_]+_[0-9]{3,})\]')

    def extract_ids(self, file_path):
        """[Greenfield Mode] Extracts unique Requirement IDs from a physical file via full scan."""
        if not os.path.exists(file_path):
            self.logger.warning(f"Audit Target Missing: {file_path}")
            return set()
        
        ids = set()
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                matches = self.id_pattern.findall(content)
                for m in matches:
                    ids.add(m)
        except Exception as e:
            self.logger.error(f"Audit Read Error ({file_path}): {e}")
        
        return ids

    def extract_diff_ids(self, file_path, src_root):
        """[Diff-Aware Mode] Extracts IDs specifically from Git diff chunks (changed lines only)."""
        ids = set()
        if not os.path.exists(file_path):
            return ids

        try:
            # Use git diff to extract only added or modified lines in the current workspace
            # This identifies 'Invasive' changes in legacy code.
            cmd = ["git", "diff", "HEAD", "--", str(file_path)]
            result = subprocess.run(cmd, cwd=src_root, capture_output=True, text=True, check=True)
            diff_content = result.stdout

            # Lines starting with '+' but not '+++' are added/modified lines
            for line in diff_content.splitlines():
                if line.startswith('+') and not line.startswith('+++'):
                    matches = self.id_pattern.findall(line)
                    for m in matches:
                        ids.add(m)
            
            # If diff is empty (no changes), return empty set
            if not diff_content:
                self.logger.info(f"No physical changes detected in diff for {file_path}")
                
        except Exception as e:
            self.logger.warning(f"Git Diff Error (Fallback to full scan): {e}")
            return self.extract_ids(file_path) # Safe fallback

        return ids

    def verify_traceability(self, source_file, target_file, is_legacy=False, src_root=None):
        """
        [v3.8.0] Enhanced Traceability Verification.
        If is_legacy=True, performs Diff-Aware audit (Grace Period).
        Otherwise, performs full physical scan audit.
        """
        source_ids = self.extract_ids(source_file)
        
        if not source_ids:
            return True, [] # No IDs to trace

        if is_legacy and src_root:
            self.logger.info(f"Applying [Legacy Grace Period] for {target_file}")
            target_ids = self.extract_diff_ids(target_file, src_root)
        else:
            target_ids = self.extract_ids(target_file)
        
        missing = list(source_ids - target_ids)
        if missing:
            # Report the gap clearly
            audit_mode = "DIFF-AWARE" if (is_legacy and src_root) else "FULL-SCAN"
            self.logger.error(f"🚨 TRACEABILITY GAP [{audit_mode}]: {len(missing)} IDs missing in {target_file}")
            for mid in sorted(missing):
                self.logger.error(f"  - Missing: {mid}")
            return False, missing
            
        self.logger.info(f"✅ TRACEABILITY PASS: All {len(source_ids)} IDs accounted for in {target_file}")
        return True, []
