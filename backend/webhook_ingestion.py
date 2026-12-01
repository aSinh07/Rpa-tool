"""Signed external-alert ingestion for the RPA control plane.

Pattern informed by gve-sw/gve_devnet_webex_controlhub_alerts_servicenow_integration:
- verify an HMAC webhook signature
- normalize an external alert
- map the alert to a ServiceNow incident payload
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class AlertIngestor:
    webhook_secret: str = "poc-webhook-secret"
    replay_window_seconds: int = 300
    _seen: Dict[str, float] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def verify_signature(self, raw_body: bytes, provided_signature: str | None) -> bool:
        if not provided_signature:
            return False
        supplied = provided_signature.lower().removeprefix("sha1=")
        expected = hmac.new(self.webhook_secret.encode("utf-8"), raw_body, hashlib.sha1).hexdigest()
        return hmac.compare_digest(supplied, expected)

    def accept_once(self, notification_id: str) -> bool:
        now = time.time()
        cutoff = now - self.replay_window_seconds
        with self._lock:
            self._seen = {key: seen_at for key, seen_at in self._seen.items() if seen_at >= cutoff}
            if notification_id in self._seen:
                return False
            self._seen[notification_id] = now
            return True

    def normalize(self, payload: Dict[str, Any]) -> Dict[str, str]:
        data = payload.get("data", payload)
        attributes = data.get("notificationAttributes", {})
        device = attributes.get("deviceName") or data.get("device") or "Unknown monitored device"
        summary = data.get("summary") or payload.get("summary") or "Automated alert received"
        alert_type = data.get("type") or payload.get("type") or "External Alert"
        notification_id = str(payload.get("notificationId") or data.get("notificationId") or payload.get("id") or "")

        description = f"Alert type: {alert_type}\nSummary: {summary}\nDevice: {device}\nNotification ID: {notification_id or 'not supplied'}"
        return {
            "short_description": f"{device}: {alert_type}",
            "description": description,
            "urgency": str(payload.get("urgency", "2")),
            "impact": str(payload.get("impact", "3")),
            "caller": str(payload.get("caller", "IT Operations")),
            "notification_id": notification_id,
        }
