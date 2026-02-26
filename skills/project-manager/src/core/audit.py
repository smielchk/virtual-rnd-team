import os
import re
import logging
from pathlib import Path

class AuditEngine:
    """
    Physical Traceability Scanner (v3.5.1 Hardened).
    Ensures REQ_IDs are consistent across Specs, Design, and Code.
    """
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        self.id_pattern = re.compile(r'\[(REQ_[A-Z0-9]+_[0-9]{3})\]')

    def extract_ids(self, file_path):
        """Extracts unique Requirement IDs from a physical file."""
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

    def verify_traceability(self, source_file, target_file):
        """
        Computes the differential between Source (PRD) and Target (Design/Code).
        Returns (success, missing_ids)
        """
        source_ids = self.extract_ids(source_file)
        target_ids = self.extract_ids(target_file)
        
        if not source_ids:
            return True, [] # No IDs to trace
            
        missing = list(source_ids - target_ids)
        if missing:
            self.logger.error(f"🚨 TRACEABILITY GAP: {len(missing)} IDs missing in {target_file}")
            for mid in sorted(missing):
                self.logger.error(f"  - Missing: {mid}")
            return False, missing
            
        self.logger.info(f"✅ TRACEABILITY PASS: All {len(source_ids)} IDs accounted for in {target_file}")
        return True, []
