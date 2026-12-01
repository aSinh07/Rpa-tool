"""ServiceNow Table API & Attachment API Client with Local Demo Simulator.

When DEMO_MODE=false, connects directly to a real ServiceNow PDI or Enterprise instance
using OAuth 2.0 or Basic Auth and updates tickets via PATCH /api/now/table/incident/{sys_id}.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from backend.config import LocalSecretVault, Settings


class ServiceNowClient:
    def __init__(self, settings: Settings, vault: LocalSecretVault):
        self.settings = settings
        self.vault = vault
        self._demo_tickets: Dict[str, Dict[str, Any]] = {}
        self._ticket_counter = 10001
        self._oauth_token: Optional[str] = None

    # --- Local Demo Ticket Store (Simulates ServiceNow Incident/RITM Table) ---
    def create_demo_ticket(
        self,
        requester_name: str,
        requested_for_email: str,
        application_name: str,
        access_role: str,
        channel: str,
    ) -> Dict[str, Any]:
        sys_id = uuid.uuid4().hex
        number = f"RITM00{self._ticket_counter}"
        self._ticket_counter += 1
        now = datetime.now(timezone.utc).isoformat()
        ticket = {
            "sys_id": sys_id,
            "number": number,
            "requester_name": requester_name,
            "requested_for_email": requested_for_email,
            "application_name": application_name,
            "access_role": access_role,
            "channel": channel,  # "desktop_rpa" or "api_first"
            "state": "Approved",
            "created_at": now,
            "updated_at": now,
            "work_notes": [f"[{now}] Request raised via ServiceNow Portal and approved by Manager."],
            "evidence_url": None,
            "execution_seconds": None,
        }
        self._demo_tickets[sys_id] = ticket
        return ticket

    def list_demo_tickets(self) -> List[Dict[str, Any]]:
        return sorted(
            self._demo_tickets.values(),
            key=lambda t: t["created_at"],
            reverse=True,
        )

    def get_demo_ticket(self, sys_id: str) -> Optional[Dict[str, Any]]:
        return self._demo_tickets.get(sys_id)

    # --- Real ServiceNow OAuth2 / Basic Auth Helpers ---
    async def _get_real_headers_and_auth(self) -> tuple[Dict[str, str], Optional[tuple[str, str]]]:
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.settings.sn_auth_mode.lower() == "oauth2" and self.settings.sn_oauth_client_id:
            if not self._oauth_token:
                token_url = f"{self.settings.sn_instance_url.rstrip('/')}/oauth_token.do"
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        token_url,
                        data={
                            "grant_type": "password",
                            "client_id": self.settings.sn_oauth_client_id,
                            "client_secret": self.vault.get_secret("SN_OAUTH_CLIENT_SECRET"),
                            "username": self.settings.sn_username,
                            "password": self.vault.get_secret("SN_PASSWORD"),
                        },
                    )
                    resp.raise_for_status()
                    self._oauth_token = resp.json()["access_token"]
            headers["Authorization"] = f"Bearer {self._oauth_token}"
            return headers, None
        return headers, (self.settings.sn_username, self.vault.get_secret("SN_PASSWORD"))

    # --- Dual-Mode Ticket Update (Demo OR Real ServiceNow Table API) ---
    async def update_ticket(
        self,
        sys_id: str,
        state: str,
        work_note: str,
        evidence_url: Optional[str] = None,
        execution_seconds: Optional[float] = None,
        table: str = "incident",
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        if self.settings.demo_mode or not self.settings.sn_instance_url:
            ticket = self._demo_tickets.get(sys_id)
            if not ticket:
                ticket = {
                    "sys_id": sys_id,
                    "number": f"EXT-{sys_id[:6].upper()}",
                    "state": state,
                    "created_at": now,
                    "updated_at": now,
                    "work_notes": [],
                    "evidence_url": evidence_url,
                    "execution_seconds": execution_seconds,
                }
                self._demo_tickets[sys_id] = ticket
            ticket["state"] = state
            ticket["updated_at"] = now
            ticket["work_notes"].append(f"[{now}] {work_note}")
            if evidence_url:
                ticket["evidence_url"] = evidence_url
            if execution_seconds is not None:
                ticket["execution_seconds"] = round(execution_seconds, 2)
            return ticket

        # Real ServiceNow Table API PATCH
        sn_state_map = {"In Progress": "2", "Resolved": "6", "Closed": "7", "Failed": "2"}
        url = f"{self.settings.sn_instance_url.rstrip('/')}/api/now/table/{table}/{sys_id}"
        payload = {
            "state": sn_state_map.get(state, "2"),
            "work_notes": work_note,
        }
        if state == "Resolved":
            payload["close_code"] = "Solved (Permanently)"
            payload["close_notes"] = work_note

        headers, auth = await self._get_real_headers_and_auth()
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.patch(url, json=payload, headers=headers, auth=auth)
            resp.raise_for_status()
            return resp.json().get("result", {})

    async def attach_evidence(
        self,
        sys_id: str,
        file_path: Path,
        table: str = "incident",
    ) -> bool:
        """Upload RPA screenshot evidence directly to ServiceNow Attachment API."""
        if self.settings.demo_mode or not self.settings.sn_instance_url or not file_path.exists():
            return False

        url = (
            f"{self.settings.sn_instance_url.rstrip('/')}/api/now/attachment/file"
            f"?table_name={table}&table_sys_id={sys_id}&file_name={file_path.name}"
        )
        headers, auth = await self._get_real_headers_and_auth()
        headers["Content-Type"] = "image/png"
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                url,
                content=file_path.read_bytes(),
                headers=headers,
                auth=auth,
            )
            resp.raise_for_status()
            return True

    async def create_incident(self, short_description: str, urgency: str, impact: str, caller: str) -> Dict[str, str]:
        payload = {"short_description": short_description, "urgency": urgency, "impact": impact, "caller_id": caller}
        if self.settings.demo_mode or not self.settings.sn_instance_url:
            return {"sys_id": uuid.uuid4().hex, "incident_number": f"INC{uuid.uuid4().int % 1000000:07d}", "status": "Created"}

        url = f"{self.settings.sn_instance_url.rstrip('/')}/api/now/table/incident"
        headers, auth = await self._get_real_headers_and_auth()
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, json=payload, headers=headers, auth=auth)
            response.raise_for_status()
            result = response.json().get("result", {})
            return {"sys_id": result.get("sys_id", ""), "incident_number": result.get("number", ""), "status": "Created"}

    async def get_incident(self, sys_id: str) -> Dict[str, Any]:
        if self.settings.demo_mode or not self.settings.sn_instance_url:
            for incident in self._demo_tickets.values():
                if incident.get("sys_id") == sys_id:
                    return incident
            return {"sys_id": sys_id, "state": "Demo not found"}

        url = f"{self.settings.sn_instance_url.rstrip('/')}/api/now/table/incident/{sys_id}"
        headers, auth = await self._get_real_headers_and_auth()
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url, headers=headers, auth=auth)
            response.raise_for_status()
            return response.json().get("result", {})
