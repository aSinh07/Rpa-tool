"""Immutable JSONL Audit & SIEM Logger (ISO 27001 A.8.15 / A.8.16)."""
from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from backend.config import LOGS_DIR
from backend.security import sanitize_payload


class SIEMLogger:
    """Append-only, hash-chained JSONL audit trail suitable for Microsoft Sentinel / SIEM."""

    def __init__(self, log_file: Path | None = None, mask_pii: bool = True):
        self.log_file = log_file or (LOGS_DIR / "siem_audit.jsonl")
        self.mask_pii = mask_pii
        self._lock = threading.Lock()
        self._recent: List[Dict[str, Any]] = []
        self._prev_hash = "GENESIS"

    def log(
        self,
        event_type: str,
        severity: str,
        iso_control: str,
        message: str,
        details: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        with self._lock:
            safe_details = sanitize_payload(details or {}, mask_pii=self.mask_pii)
            record: Dict[str, Any] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": event_type,
                "severity": severity,
                "iso_control": iso_control,
                "message": message,
                "details": safe_details,
                "prev_hash": self._prev_hash,
            }
            digest_source = json.dumps(record, sort_keys=True).encode("utf-8")
            record["integrity_hash"] = hashlib.sha256(digest_source).hexdigest()[:16]
            self._prev_hash = record["integrity_hash"]

            with self.log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")

            self._recent.insert(0, record)
            if len(self._recent) > 100:
                self._recent.pop()
            return record

    def get_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._recent[:limit])
