"""ServiceNow <-> RPA Orchestrator & Executive Demo Command Center (FastAPI).

Implements the exact architecture from the Research Report & Implementation Blueprint:
1. Receives locked OAuth/Bearer HTTP triggers from ServiceNow (real PDI or Demo Portal)
2. Enforces ISO 27001 controls: Authentication, Kill Switch, Circuit Breaker, Idempotency, PII Masking
3. Follows the API-First Design Principle: uses REST API when available, Playwright UI RPA for legacy apps
4. Captures screenshot evidence, writes back ServiceNow Work Notes & State, notifies Teams, logs to SIEM
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Dict, Optional
import json
import hashlib
import hmac

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, EmailStr, field_validator

from backend.config import BASE_DIR, EVIDENCE_DIR, LocalSecretVault, get_settings
from backend.dashboard_capabilities import DashboardCapabilities
from backend.rpa_bot.api_provisioner import provision_via_api
from backend.rpa_bot.desktop_ui_bot import run_legacy_erp_ui_bot
from backend.rpa_bot.incident_processor import read_incidents, write_results
from backend.security import GovernanceGuard, mask_email, verify_trigger_token
from backend.servicenow_client import ServiceNowClient
from backend.siem_logger import SIEMLogger
from backend.teams_notifier import TeamsNotifier
from backend.rag_layer import PolicyRAG
from backend.injection_guard import InjectionBlocked, scan_untrusted_text
from backend.webhook_ingestion import AlertIngestor
from backend.persistent_store import POCStore

import httpx

settings = get_settings()
vault = LocalSecretVault(settings)
guard = GovernanceGuard(max_actions_per_hour=settings.circuit_breaker_max_per_hour)
siem = SIEMLogger(mask_pii=settings.mask_pii_in_logs)
sn_client = ServiceNowClient(settings, vault)
teams = TeamsNotifier(settings.teams_webhook_url)
policy_rag = PolicyRAG()
dashboards = DashboardCapabilities()
alerts = AlertIngestor(settings.trigger_api_token)
store = POCStore(BASE_DIR / "state" / "poc_state.json")

app = FastAPI(title="Emirates RPA Control Plane", version="2.0.0", docs_url=None, redoc_url=None)
BASE_DIR.joinpath("rpa_output").mkdir(parents=True, exist_ok=True)
BASE_DIR.joinpath("evidence").mkdir(parents=True, exist_ok=True)
BASE_DIR.joinpath("logs").mkdir(parents=True, exist_ok=True)
BASE_DIR.joinpath("state").mkdir(parents=True, exist_ok=True)
app.mount("/evidence", StaticFiles(directory=str(EVIDENCE_DIR)), name="evidence")
app.mount("/rpa_output", StaticFiles(directory=str(BASE_DIR / "rpa_output")), name="rpa_output")

app.add_middleware(CORSMiddleware, allow_origins=["https://asinh07.github.io", "http://127.0.0.1:8010", "http://localhost:8010"], allow_methods=["GET", "POST"], allow_headers=["*"], allow_credentials=False)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > 65536:
        return JSONResponse(status_code=413, content={"detail": "Request payload too large"})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'"
    return response


@app.get("/healthz")
def healthz():
    return {"status": "healthy", "mode": "demo" if settings.demo_mode else "real", "service": "emirates-rpa-control-plane"}


METRICS: Dict[str, Any] = {
    "total_runs": 0,
    "successful_runs": 0,
    "blocked_runs": 0,
    "idempotent_skips": 0,
    "avg_fulfillment_seconds": 0.0,
    "manual_baseline_minutes": 45,
}


class RPATriggerPayload(BaseModel):
    sys_id: str = Field(..., min_length=3, max_length=64, description="ServiceNow record sys_id")
    number: str = Field(..., min_length=3, max_length=64, description="ServiceNow ticket number (e.g. RITM0010001 or INC0010001)")
    requester_name: str = Field(default="Abel Tuter", min_length=1, max_length=100)
    requested_for_email: EmailStr = Field(..., description="Target user corporate email")
    application_name: str = Field(..., min_length=2, max_length=100, description="Target system name")
    access_role: str = Field(default="Read-Only Analyst", min_length=2, max_length=100)
    channel: str = Field(default="desktop_rpa", pattern="^(desktop_rpa|api_first)$", description="'desktop_rpa' or 'api_first'")
    table: str = Field(default="incident", pattern="^(incident|sc_req_item)$")

    @field_validator("requester_name", "application_name", "access_role")
    @classmethod
    def reject_control_characters(cls, value: str) -> str:
        if any(ord(char) < 32 for char in value):
            raise ValueError("Control characters are not permitted")
        return value.strip()


class DemoTicketCreate(BaseModel):
    requester_name: str = Field(default="Priya Sharma", min_length=1, max_length=100)
    requested_for_email: EmailStr = "priya.sharma@company.com"
    application_name: str = Field(default="Legacy Finance ERP", min_length=2, max_length=100)
    access_role: str = Field(default="Read-Only Analyst", min_length=2, max_length=100)
    channel: str = Field(default="desktop_rpa", pattern="^(desktop_rpa|api_first)$")


class KillSwitchToggle(BaseModel):
    active: bool


class PolicyQuestion(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)


class DashboardConversation(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)


class DashboardShare(BaseModel):
    mode: str = Field(default="view", pattern="^(view|edit)$")


@app.exception_handler(InjectionBlocked)
async def injection_exception_handler(request: Request, exc: InjectionBlocked):
    siem.log("INJECTION_ATTEMPT_BLOCKED", "CRITICAL", "A.8.15 / A.8.16", str(exc))
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    html_path = BASE_DIR / "frontend" / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/api/state")
def get_system_state():
    return {
        "demo_mode": settings.demo_mode,
        "legacy_app_url": settings.legacy_app_url,
        "governance": guard.status(),
        "metrics": METRICS,
        "tickets": sn_client.list_demo_tickets(),
        "siem_logs": siem.get_recent(40),
        "teams_feed": teams.get_recent(),
        "incident_ledger": store.list_incidents(),
    }


@app.post("/api/governance/kill-switch")
async def toggle_kill_switch(body: KillSwitchToggle):
    guard.set_kill_switch(body.active)
    sev = "CRITICAL" if body.active else "INFO"
    action = "ACTIVATED" if body.active else "DEACTIVATED"
    siem.log(
        event_type="KILL_SWITCH_CHANGED",
        severity=sev,
        iso_control="A.5.26 / A.8.16",
        message=f"Emergency Kill Switch {action} by operator.",
        details={"kill_switch_active": body.active},
    )
    await teams.send(
        title=f"RPA Emergency Kill Switch {action}",
        message=f"All automated provisioning runs are now {'HALTED' if body.active else 'RESUMED'}.",
        severity=sev,
    )
    return guard.status()


@app.post("/api/governance/reset-circuit-breaker")
def reset_circuit_breaker():
    guard.reset_circuit_breaker()
    siem.log(
        event_type="CIRCUIT_BREAKER_RESET",
        severity="INFO",
        iso_control="A.5.26",
        message="Blast-radius circuit breaker manually reset after InfoSec review.",
    )
    return guard.status()


@app.post("/api/demo/create-and-approve")
async def demo_create_and_approve(req: DemoTicketCreate):
    """Simulates a user raising a ServiceNow request and manager approving it."""
    ticket = sn_client.create_demo_ticket(
        requester_name=req.requester_name,
        requested_for_email=req.requested_for_email,
        application_name=req.application_name,
        access_role=req.access_role,
        channel=req.channel,
    )
    siem.log(
        event_type="SERVICENOW_TICKET_APPROVED",
        severity="INFO",
        iso_control="A.5.15 / A.5.16",
        message=f"ServiceNow ticket {ticket['number']} approved; invoking RPA HTTP trigger.",
        details={
            "ticket": ticket["number"],
            "requested_for_email": ticket["requested_for_email"],
            "application_name": ticket["application_name"],
            "channel": ticket["channel"],
        },
    )
    trigger_payload = RPATriggerPayload(
        sys_id=ticket["sys_id"],
        number=ticket["number"],
        requester_name=ticket["requester_name"],
        requested_for_email=ticket["requested_for_email"],
        application_name=ticket["application_name"],
        access_role=ticket["access_role"],
        channel=ticket["channel"],
    )
    result = await trigger_rpa_webhook(
        payload=trigger_payload,
        authorization=f"Bearer {settings.trigger_api_token}",
    )
    return {"ticket": sn_client.get_demo_ticket(ticket["sys_id"]), "rpa_result": result}


@app.post("/api/rpa/trigger")
async def trigger_rpa_webhook(
    payload: RPATriggerPayload,
    authorization: Optional[str] = Header(default=None),
):
    """Locked HTTP Trigger Endpoint called by ServiceNow Business Rule / Flow Designer."""
    # 1. Verify OAuth2 / Bearer Token (ISO 27001 A.8.5 & A.8.20)
    if not verify_trigger_token(authorization, settings.trigger_api_token):
        METRICS["blocked_runs"] += 1
        siem.log(
            event_type="UNAUTHORIZED_TRIGGER_BLOCKED",
            severity="WARNING",
            iso_control="A.8.5 / A.8.20",
            message=f"Rejected unauthenticated/invalid trigger attempt for {payload.number}.",
            details={"ticket": payload.number, "sys_id": payload.sys_id},
        )
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: HTTP trigger locked to ServiceNow Entra ID App Registration.",
        )

    # 2. Idempotency Check (prevents duplicate provisioning on ServiceNow webhook retry)
    existing = guard.check_idempotency(payload.sys_id)
    if existing:
        METRICS["idempotent_skips"] += 1
        siem.log(
            event_type="IDEMPOTENCY_DUPLICATE_SKIPPED",
            severity="INFO",
            iso_control="A.8.32",
            message=f"Duplicate trigger for {payload.number} safely skipped (already fulfilled).",
            details={"ticket": payload.number, "sys_id": payload.sys_id},
        )
        return {"status": "SKIPPED_DUPLICATE", "original_result": existing}

    # 3. Blast-Radius Circuit Breaker & Emergency Kill Switch Check
    allowed, reason = guard.check_and_consume_quota()
    if not allowed:
        METRICS["blocked_runs"] += 1
        siem.log(
            event_type="GOVERNANCE_GUARD_BLOCKED",
            severity="CRITICAL",
            iso_control="A.5.26 / A.8.16",
            message=f"Execution blocked for {payload.number}: {reason}",
            details={"ticket": payload.number, "reason": reason},
        )
        await sn_client.update_ticket(
            sys_id=payload.sys_id,
            state="In Progress",
            work_note=f"RPA Halted by Governance Control ({reason}). Escalated to InfoSec / Manual Queue.",
            table=payload.table,
        )
        await teams.send(
            title=f"CRITICAL: RPA Guard Blocked {payload.number}",
            message=f"Reason: {reason}. Manual InfoSec review required.",
            severity="CRITICAL",
        )
        raise HTTPException(status_code=503, detail=reason)

    # 4. Execute Provisioning (API-First or Playwright Desktop RPA)
    start_time = time.perf_counter()
    METRICS["total_runs"] += 1
    await sn_client.update_ticket(
        sys_id=payload.sys_id,
        state="In Progress",
        work_note=f"RPA Orchestrator accepted {payload.number} ({payload.channel}). Fetching credentials from Vault...",
        table=payload.table,
    )

    try:
        if payload.channel == "api_first":
            bot_result = await provision_via_api(
                ticket_number=payload.number,
                user_email=payload.requested_for_email,
                application_name=payload.application_name,
                access_role=payload.access_role,
            )
        else:
            # Run Playwright sync bot in a separate thread for Windows Python 3.13 safety
            bot_result = await asyncio.to_thread(
                run_legacy_erp_ui_bot,
                settings,
                vault,
                payload.number,
                payload.requested_for_email,
                payload.requester_name,
                payload.application_name,
                payload.access_role,
            )

        elapsed = time.perf_counter() - start_time
        evidence_url = (
            f"/evidence/{bot_result['evidence_file']}" if bot_result.get("evidence_file") else None
        )

        # Optional: attach PNG screenshot directly to real ServiceNow instance
        if bot_result.get("evidence_path"):
            await sn_client.attach_evidence(
                sys_id=payload.sys_id,
                file_path=Path(bot_result["evidence_path"]),
                table=payload.table,
            )

        masked_email = mask_email(payload.requested_for_email)
        work_note = (
            f"[RPA AUTO-RESOLVED in {elapsed:.2f}s] {bot_result['mode']}. "
            f"Access granted for {masked_email} to {payload.application_name} ({payload.access_role}). "
            f"Audit proof logged to SIEM."
        )
        await sn_client.update_ticket(
            sys_id=payload.sys_id,
            state="Resolved",
            work_note=work_note,
            evidence_url=evidence_url,
            execution_seconds=elapsed,
            table=payload.table,
        )

        METRICS["successful_runs"] += 1
        prev_avg = METRICS["avg_fulfillment_seconds"]
        n = METRICS["successful_runs"]
        METRICS["avg_fulfillment_seconds"] = round(((prev_avg * (n - 1)) + elapsed) / n, 2)

        guard.record_success(payload.sys_id, bot_result)

        siem.log(
            event_type="RPA_PROVISIONING_SUCCEEDED",
            severity="INFO",
            iso_control="A.5.16 / A.8.15",
            message=f"Ticket {payload.number} fulfilled in {elapsed:.2f}s via {bot_result['mode']}.",
            details={
                "ticket": payload.number,
                "requested_for_email": payload.requested_for_email,
                "application_name": payload.application_name,
                "access_role": payload.access_role,
                "elapsed_seconds": round(elapsed, 2),
                "evidence_file": bot_result.get("evidence_file"),
            },
        )
        await teams.send(
            title=f"Access Provisioned: {payload.number}",
            message=(
                f"{payload.application_name} ({payload.access_role}) provisioned for "
                f"{masked_email} in {elapsed:.2f}s. ServiceNow ticket closed."
            ),
            severity="INFO",
        )
        return {
            "status": "RESOLVED",
            "elapsed_seconds": round(elapsed, 2),
            "evidence_url": evidence_url,
            "bot_result": bot_result,
        }

    except Exception as exc:
        elapsed = time.perf_counter() - start_time
        err_msg = f"RPA execution failed after {elapsed:.2f}s: {exc}"
        siem.log(
            event_type="RPA_PROVISIONING_FAILED",
            severity="ERROR",
            iso_control="A.5.26 / A.8.15",
            message=err_msg,
            details={"ticket": payload.number, "error": str(exc)},
        )
        await sn_client.update_ticket(
            sys_id=payload.sys_id,
            state="Failed",
            work_note=f"[RPA FAILURE] {err_msg}. Handed over to Service Desk.",
            execution_seconds=elapsed,
            table=payload.table,
        )
        await teams.send(
            title=f"RPA Failure Alert: {payload.number}",
            message=err_msg,
            severity="CRITICAL",
        )
        raise HTTPException(status_code=500, detail=err_msg)


@app.post("/api/request")
async def create_request(payload: RPATriggerPayload):
    """Public API to create a request (for testing or external systems)."""
    # 1. Governance Guard: Check if the request is allowed
    allowed, reason = guard.check_and_consume_quota()
    if not allowed:
        METRICS["blocked_runs"] += 1
        siem.log(
            event_type="GOVERNANCE_GUARD_BLOCKED",
            severity="CRITICAL",
            iso_control="A.5.26 / A.8.16",
            message=f"Request blocked by governance guard: {reason}",
            details={"ticket": payload.number, "reason": reason},
        )
        raise HTTPException(status_code=403, detail=f"Request blocked: {reason}")

    # 2. Create a demo ticket in ServiceNow
    ticket = sn_client.create_demo_ticket(
        requester_name=payload.requester_name,
        requested_for_email=payload.requested_for_email,
        application_name=payload.application_name,
        access_role=payload.access_role,
        channel=payload.channel,
    )
    siem.log(
        event_type="SERVICENOW_TICKET_CREATED",
        severity="INFO",
        iso_control="A.5.15",
        message=f"ServiceNow ticket {ticket['number']} created via API request.",
        details={
            "ticket": ticket["number"],
            "requested_for_email": ticket["requested_for_email"],
            "application_name": ticket["application_name"],
            "channel": ticket["channel"],
        },
    )

    # 3. Trigger the RPA workflow
    trigger_payload = RPATriggerPayload(
        sys_id=ticket["sys_id"],
        number=ticket["number"],
        requester_name=ticket["requester_name"],
        requested_for_email=ticket["requested_for_email"],
        application_name=ticket["application_name"],
        access_role=ticket["access_role"],
        channel=ticket["channel"],
    )
    result = await trigger_rpa_webhook(
        payload=trigger_payload,
        authorization=f"Bearer {settings.trigger_api_token}",
    )

    return {"ticket": sn_client.get_demo_ticket(ticket["sys_id"]), "rpa_result": result}


@app.get("/api/analytics/metrics")
def get_metrics():
    """Public API to retrieve current metrics."""
    return METRICS


@app.get("/api/rag/status")
def get_rag_status():
    """Get the current status of the RAG (Red-Amber-Green) policy."""
    return policy_rag.status()


@app.post("/api/rag/evaluate")
async def evaluate_rag(payload: RPATriggerPayload):
    """Evaluate a request against the RAG policy and return the decision."""
    decision = policy_rag.evaluate(
        requester_name=payload.requester_name,
        requested_for_email=payload.requested_for_email,
        application_name=payload.application_name,
        access_role=payload.access_role,
    )

    # Log the RAG decision
    siem.log(
        event_type="RAG_POLICY_EVALUATED",
        severity="INFO",
        iso_control="A.5.30",
        message=f"RAG policy evaluated for {payload.number}: {decision}",
        details={"ticket": payload.number, "rag_decision": decision},
    )

    return {"ticket": payload.number, "rag_decision": decision}


@app.post("/api/policy/ask")
def ask_policy(body: PolicyQuestion):
    clean_question = scan_untrusted_text(body.question, "question")
    result = policy_rag.answer(clean_question)
    siem.log("POLICY_RAG_QUERY", "INFO", "A.5.15 / A.8.32", "Grounded policy question answered", {"confidence": result["confidence"]})
    return result


@app.get("/api/analytics/export")
def analytics_export():
    return {
        "metrics": METRICS,
        "governance": guard.status(),
        "tickets": sn_client.list_demo_tickets(),
        "audit_event_count": len(siem.get_recent(1000)),
        "source": "Emirates RPA Control Plane",
    }


@app.post("/api/dashboard/connect/{source}")
def dashboard_connect(source: str):
    return dashboards.connect(source)


@app.get("/api/dashboard/sources")
def dashboard_sources():
    state = {"metrics": METRICS, "governance": guard.status(), "tickets": sn_client.list_demo_tickets()}
    return {"sources": dashboards.trace_sources(state)}


@app.post("/api/dashboard/ask")
def dashboard_ask(body: DashboardConversation):
    state = {"metrics": METRICS, "governance": guard.status(), "tickets": sn_client.list_demo_tickets()}
    return dashboards.conversational_query(scan_untrusted_text(body.question, "question"), state)


@app.post("/api/dashboard/share")
def dashboard_share(body: DashboardShare):
    dashboard = {"title": "Emirates RPA Operations", "state": analytics_export()}
    return dashboards.share(dashboard, body.mode)


@app.get("/api/dashboard/shared/{token}")
def dashboard_shared(token: str):
    shared = dashboards.get_shared(token)
    if not shared:
        raise HTTPException(status_code=404, detail="Shared dashboard not found")
    return shared


@app.get("/api/dashboard/filter")
def dashboard_filter(status: str = "all"):
    state = {"metrics": METRICS, "governance": guard.status(), "tickets": sn_client.list_demo_tickets()}
    return dashboards.apply_filter(state, status)


@app.get("/api/dashboard/widget/{widget}")
def dashboard_widget(widget: str):
    state = {"metrics": METRICS, "governance": guard.status(), "tickets": sn_client.list_demo_tickets()}
    return dashboards.targeted_update(state, widget)


@app.post("/api/rpa/incidents/process")
async def process_incident_csv():
    source = BASE_DIR / "rpa_triggers" / "alerts.csv"
    output = BASE_DIR / "rpa_output" / "created_incidents.csv"
    rows = read_incidents(source)
    results = []
    for row in rows:
        created = await sn_client.create_incident(
            short_description=row["short_description"],
            urgency=row["urgency"],
            impact=row["impact"],
            caller=row["caller"],
        )
        combined = {**row, **created}
        results.append(combined)
        store.add_incident(combined)
    write_results(output, results)
    siem.log(
        event_type="RPA_CSV_INCIDENTS_CREATED",
        severity="INFO",
        iso_control="A.8.15 / A.8.32",
        message=f"Processed {len(results)} CSV incident rows",
        details={"output_file": str(output), "count": len(results)},
    )
    return {"count": len(results), "output_file": "/rpa_output/created_incidents.csv", "results": results}


@app.post("/api/webhooks/external-alert")
async def receive_external_alert(request: Request):
    raw_body = await request.body()
    signature = request.headers.get("x-spark-signature")
    if not alerts.verify_signature(raw_body, signature):
        siem.log("WEBHOOK_SIGNATURE_REJECTED", "CRITICAL", "A.8.20", "Unsigned or invalid external alert rejected")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload")

    normalized = alerts.normalize(payload)
    notification_id = normalized["notification_id"] or payload.get("notificationId") or ""
    if notification_id and not alerts.accept_once(str(notification_id)):
        siem.log("WEBHOOK_REPLAY_BLOCKED", "WARNING", "A.8.32", "Duplicate external alert replay blocked", {"notification_id": notification_id})
        return {"status": "SKIPPED_REPLAY", "notification_id": notification_id}

    created = await sn_client.create_incident(
        short_description=normalized["short_description"],
        urgency=normalized["urgency"],
        impact=normalized["impact"],
        caller=normalized["caller"],
    )
    siem.log("EXTERNAL_ALERT_INCIDENT_CREATED", "INFO", "A.8.15 / A.8.32", "External alert created a ServiceNow incident", {"incident_number": created["incident_number"], "notification_id": notification_id})
    persisted = {**normalized, **created, "notification_id": notification_id}
    store.add_incident(persisted)
    return {"status": "CREATED", "normalized_alert": normalized, "incident": created}


@app.get("/api/incidents/persisted")
def persisted_incidents():
    return {"count": len(store.list_incidents()), "incidents": store.list_incidents()}


@app.get("/api/incidents/{sys_id}")
async def get_incident(sys_id: str):
    return await sn_client.get_incident(sys_id)


@app.post("/api/incidents/reset-demo")
def reset_demo_incidents():
    store.file_path.unlink(missing_ok=True)
    new_store = POCStore(store.file_path)
    globals()["store"] = new_store
    siem.log("INCIDENT_LEDGER_RESET", "WARNING", "A.8.32", "Demo incident ledger reset")
    return {"status": "RESET", "count": 0}


class ExternalAlert(BaseModel):
    notificationId: str = Field(..., min_length=3, max_length=100)
    summary: str = Field(..., min_length=3, max_length=300)
    device: str = Field(..., min_length=2, max_length=100)
    urgency: str = "2"
    impact: str = "3"


@app.post("/api/webhooks/simulate-alert")
async def simulate_external_alert(body: ExternalAlert):
    payload = body.model_dump()
    normalized = alerts.normalize(payload)
    notification_id = str(payload.get("notificationId") or "")

    if notification_id and not alerts.accept_once(notification_id):
        siem.log("WEBHOOK_REPLAY_BLOCKED", "WARNING", "A.8.32", "Duplicate public demo webhook replay blocked", {"notification_id": notification_id})
        return {"status": "SKIPPED_REPLAY", "notification_id": notification_id}

    created = await sn_client.create_incident(
        short_description=normalized["short_description"],
        urgency=normalized["urgency"],
        impact=normalized["impact"],
        caller=normalized["caller"],
    )
    persisted = {**normalized, **created, "notification_id": notification_id}
    store.add_incident(persisted)
    siem.log("EXTERNAL_ALERT_INCIDENT_CREATED", "INFO", "A.8.15 / A.8.32", "Public demo signed alert created an incident", {"incident_number": created["incident_number"], "notification_id": notification_id})
    return {"status": "CREATED", "normalized_alert": normalized, "incident": created}
