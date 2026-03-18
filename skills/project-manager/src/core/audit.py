import os
import re
import logging
from pathlib import Path

class AuditEngine:
    """
    Physical Traceability Scanner (v3.8.0 Smart-Core Decoupled).
    Industrial-grade audit: Reads PRD.md for all IDs, and ONLY scans traceability_manifest.json for implemented IDs.
    Completely removes invasive source-code inline scanning to prevent AI hallucinations and high rejection rates.
    """
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        # [v3.7.8] Support underscores in FEATURE: [REQ_[FEATURE]_001]
        self.id_pattern = re.compile(r'\[(REQ_[A-Z0-9_]+_[0-9]{3,})\]')

    def extract_ids(self, file_path):
        """Extracts unique Requirement IDs from a physical file (PRD or Manifest)."""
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

    def verify_traceability(self, source_file, target_file, is_legacy=False, src_root=None):
        """
        [v3.8.0] Decoupled Traceability Verification.
        source_file: Typically the PRD.md path.
        target_file: Will be forcefully redirected to find `traceability_manifest.json` in the .staging directory
                     or the target's directory, abandoning old source code scanning.
        """
        source_ids = self.extract_ids(source_file)
        
        if not source_ids:
            return True, [] # No IDs to trace

        # Force target to traceability_manifest.json (v3.8.0 Decoupled mode)
        target_path = Path(target_file)
        manifest_path = None
        
        if target_path.name == "traceability_manifest.json":
            manifest_path = target_path
        else:
            # Try to locate the .staging directory based on the target
            # e.g., if target is src/ or .staging/src/, find .staging/traceability_manifest.json
            parts = target_path.parts
            if ".staging" in parts:
                staging_idx = parts.index(".staging")
                manifest_path = Path(*parts[:staging_idx+1]) / "traceability_manifest.json"
            else:
                # Fallback: assume it's next to the target or one level up
                if target_path.is_dir():
                    manifest_path = target_path / ".staging" / "traceability_manifest.json"
                    if not manifest_path.exists():
                        manifest_path = target_path / "traceability_manifest.json"
                else:
                    manifest_path = target_path.parent / ".staging" / "traceability_manifest.json"
                    if not manifest_path.exists():
                         manifest_path = target_path.parent / "traceability_manifest.json"

        self.logger.info(f"🔍 [v3.8.0 Decoupled Audit] Redirecting scan to Manifest: {manifest_path}")

        if not manifest_path or not manifest_path.exists():
            self.logger.error(f"🚨 TRACEABILITY GAP: Manifest not found at {manifest_path}. Coder MUST generate traceability_manifest.json!")
            return False, list(source_ids)

        target_ids = self.extract_ids(str(manifest_path))
        
        missing = list(source_ids - target_ids)
        if missing:
            self.logger.error(f"🚨 TRACEABILITY GAP [MANIFEST]: {len(missing)} IDs missing in {manifest_path}")
            for mid in sorted(missing):
                self.logger.error(f"  - Missing: {mid}")
            return False, missing
            
        self.logger.info(f"✅ TRACEABILITY PASS: All {len(source_ids)} IDs accounted for in Manifest.")
        return True, []
