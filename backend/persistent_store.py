"""Lightweight persistent state for the POC. JSON-backed and thread-safe."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, Optional


class POCStore:
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        if not self.file_path.exists():
            self._write({"incidents": [], "events": [], "metrics": {}})

    def _read(self) -> Dict[str, Any]:
        try:
            return json.loads(self.file_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, FileNotFoundError):
            return {"incidents": [], "events": [], "metrics": {}}

    def _write(self, state: Dict[str, Any]) -> None:
        temporary = self.file_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        temporary.replace(self.file_path)

    def add_incident(self, incident: Dict[str, Any]) -> None:
        with self._lock:
            state = self._read()
            existing = {item.get("incident_number"): item for item in state["incidents"]}
            existing[incident["incident_number"]] = incident
            state["incidents"] = list(existing.values())
            self._write(state)

    def list_incidents(self) -> list[Dict[str, Any]]:
        with self._lock:
            return list(self._read().get("incidents", []))

    def save_metrics(self, metrics: Dict[str, Any]) -> None:
        with self._lock:
            state = self._read()
            state["metrics"] = metrics
            self._write(state)

    def get_metrics(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._read().get("metrics", {}))
