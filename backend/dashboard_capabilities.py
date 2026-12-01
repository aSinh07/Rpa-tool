"""OpenDashboards-inspired capabilities for the local control plane demo."""
from __future__ import annotations

import re
import uuid
from typing import Any


class DashboardCapabilities:
    def __init__(self) -> None:
        self.shared_dashboards: dict[str, dict[str, Any]] = {}

    def connect(self, source: str) -> dict[str, Any]:
        allowed = {"service_now", "rpa_evidence", "siem", "mcp", "postgresql"}
        if source not in allowed:
            return {"connected": False, "reason": "source_not_supported"}
        return {"connected": True, "source": source, "status": "live_demo_source"}

    def trace_sources(self, state: dict[str, Any]) -> list[dict[str, str]]:
        return [
            {"widget": "Fulfilled tickets", "source": "GET /api/state", "field": "metrics.successful_runs"},
            {"widget": "Governance quota", "source": "GovernanceGuard.status", "field": "governance.actions_last_hour"},
            {"widget": "Ticket evidence", "source": "ServiceNowClient", "field": "tickets.evidence_url"},
            {"widget": "Audit stream", "source": "SIEMLogger", "field": "siem_logs.integrity_hash"},
        ]

    def conversational_query(self, question: str, state: dict[str, Any]) -> dict[str, Any]:
        text = question.lower()
        metrics = state.get("metrics", {})
        governance = state.get("governance", {})
        if "ticket" in text or "fulfill" in text:
            return {"answer": f"There are {metrics.get('successful_runs', 0)} fulfilled tickets.", "widget": "success_count"}
        if "latency" in text or "time" in text:
            return {"answer": f"Average fulfillment time is {metrics.get('avg_fulfillment_seconds', 0)} seconds.", "widget": "latency"}
        if "circuit" in text or "quota" in text:
            return {"answer": f"The quota is {governance.get('actions_last_hour', 0)} of {governance.get('max_actions_per_hour', 5)} actions.", "widget": "governance"}
        if "block" in text or "security" in text:
            return {"answer": f"There are {metrics.get('blocked_runs', 0)} blocked runs.", "widget": "security"}
        return {"answer": "I can summarize tickets, latency, quota, or blocked runs.", "widget": "help"}

    def share(self, dashboard: dict[str, Any], mode: str = "view") -> dict[str, str]:
        token = uuid.uuid4().hex[:12]
        self.shared_dashboards[token] = {"mode": mode if mode in {"view", "edit"} else "view", "dashboard": dashboard}
        return {"token": token, "url": f"/dashboard/shared/{token}"}

    def get_shared(self, token: str) -> dict[str, Any] | None:
        return self.shared_dashboards.get(token)

    def apply_filter(self, state: dict[str, Any], status: str = "all") -> dict[str, Any]:
        filtered = state.copy()
        if status != "all":
            tickets = state.get("tickets", [])
            filtered["tickets"] = [ticket for ticket in tickets if ticket.get("state", "").lower() == status.lower()]
        return filtered

    def targeted_update(self, state: dict[str, Any], widget: str) -> dict[str, Any]:
        metrics = state.get("metrics", {})
        governance = state.get("governance", {})
        updates = {
            "success": {"successful_runs": metrics.get("successful_runs", 0)},
            "latency": {"avg_fulfillment_seconds": metrics.get("avg_fulfillment_seconds", 0)},
            "security": {"blocked_runs": metrics.get("blocked_runs", 0), "kill_switch": governance.get("kill_switch_active", False)},
        }
        return {"widget": widget, "value": updates.get(widget, state)}
