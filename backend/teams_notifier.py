"""Microsoft Teams Notification Client (Webhook + Local Demo Feed)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx


class TeamsNotifier:
    def __init__(self, webhook_url: str = ""):
        self.webhook_url = webhook_url.strip()
        self._messages: List[Dict[str, Any]] = []

    async def send(self, title: str, message: str, severity: str = "INFO") -> Dict[str, Any]:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "title": title,
            "message": message,
            "severity": severity,
            "delivered_to_teams": False,
        }
        if self.webhook_url:
            card = {
                "@type": "MessageCard",
                "@context": "http://schema.org/extensions",
                "summary": title,
                "themeColor": "D13438" if severity == "CRITICAL" else "0078D4",
                "title": title,
                "text": message,
            }
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(self.webhook_url, json=card)
                    entry["delivered_to_teams"] = resp.status_code in (200, 202)
            except Exception as exc:
                entry["error"] = str(exc)

        self._messages.insert(0, entry)
        if len(self._messages) > 50:
            self._messages.pop()
        return entry

    def get_recent(self) -> List[Dict[str, Any]]:
        return list(self._messages)
