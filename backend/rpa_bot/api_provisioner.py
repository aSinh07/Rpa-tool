"""API-First Provisioner (Design Principle: Use APIs wherever available before UI RPA)."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict


async def provision_via_api(
    ticket_number: str,
    user_email: str,
    application_name: str,
    access_role: str,
) -> Dict[str, Any]:
    """Simulate a fast Microsoft Graph / Entra ID REST API provisioning call.

    Swap this body with an httpx POST to:
    https://graph.microsoft.com/v1.0/groups/{group-id}/members/$ref
    using an Entra ID Service Principal for production deployment.
    """
    await asyncio.sleep(0.8)  # Simulates network round-trip to Entra ID Graph API
    return {
        "mode": "API_FIRST (Cloud Flow / Graph API)",
        "status": "PROVISIONED",
        "ticket_number": ticket_number,
        "target_system": application_name,
        "assigned_role": access_role,
        "provisioned_at": datetime.now(timezone.utc).isoformat(),
        "evidence_file": None,
        "summary": f"Added user to '{application_name}' ({access_role}) via REST API in <1s.",
    }
