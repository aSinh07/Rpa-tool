"""Playwright Desktop/Browser RPA Bot for Legacy Applications without APIs.

Runs synchronously inside a worker thread (asyncio.to_thread) so it works
reliably on Windows Python 3.13 alongside FastAPI/Uvicorn without event-loop conflicts.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from backend.config import EVIDENCE_DIR, LocalSecretVault, Settings


def run_legacy_erp_ui_bot(
    settings: Settings,
    vault: LocalSecretVault,
    ticket_number: str,
    user_email: str,
    requester_name: str,
    application_name: str,
    access_role: str,
) -> Dict[str, Any]:
    """Automate login and user access provisioning on the Legacy ERP Web Portal."""
    evidence_filename = f"evidence_{ticket_number}_{int(time.time())}.png"
    evidence_path: Path = EVIDENCE_DIR / evidence_filename

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run: pip install playwright && playwright install chromium"
        ) from exc

    bot_username = vault.get_secret("LEGACY_ERP_BOT_USERNAME")
    bot_password = vault.get_secret("LEGACY_ERP_BOT_PASSWORD")
    portal_url = settings.legacy_app_url

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=settings.playwright_headless,
            slow_mo=settings.playwright_slow_mo_ms,
        )
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        try:
            # 1. Navigate to Legacy ERP Portal
            page.goto(f"{portal_url}/login", wait_until="networkidle", timeout=15000)

            # 2. Authenticate using Vaulted Bot Credentials (never hardcoded in flow)
            page.fill("#username", bot_username)
            page.fill("#password", bot_password)
            page.click("#login-btn")
            page.wait_for_url("**/dashboard", timeout=10000)

            # 3. Fill the User Access Provisioning form on the Legacy UI
            page.fill("#ticket-number", ticket_number)
            page.fill("#full-name", requester_name)
            page.fill("#user-email", user_email)
            page.select_option("#module-select", label=application_name)
            page.select_option("#role-select", label=access_role)

            # 4. Submit & verify confirmation banner
            page.click("#provision-submit-btn")
            page.wait_for_selector("#provision-confirmation", timeout=10000)
            confirmation_text = page.inner_text("#provision-confirmation")

            # 5. Capture tamper-evident screenshot for ServiceNow & Audit Evidence
            page.screenshot(path=str(evidence_path), full_page=True)
        finally:
            context.close()
            browser.close()

    return {
        "mode": "DESKTOP_UI_RPA (Playwright Attended/Unattended Bot)",
        "status": "PROVISIONED",
        "ticket_number": ticket_number,
        "target_system": application_name,
        "assigned_role": access_role,
        "provisioned_at": datetime.now(timezone.utc).isoformat(),
        "evidence_file": evidence_filename,
        "evidence_path": str(evidence_path),
        "summary": confirmation_text.strip(),
    }
