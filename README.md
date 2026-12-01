# ServiceNow ↔ RPA Integration — Working PoC Codebase

A complete, runnable Proof of Concept (PoC) implementing the **User Access Provisioning** use case and **ISO 27001:2022 security controls** from the *RPA–ServiceNow Integration Research Report and Implementation Blueprint*.

Works in **two modes**:
1. **Live Demo Sandbox Mode (`DEMO_MODE=true`)** — Zero external accounts required. Includes an interactive ServiceNow Portal simulator, a real **Legacy Finance ERP** web portal (with NO API), a real **Playwright RPA Bot** that visibly opens Chromium to provision access and capture screenshot evidence, and a live **ISO 27001 Governance & SIEM Dashboard**.
2. **Real ServiceNow PDI Mode (`DEMO_MODE=false`)** — Connects directly to your ServiceNow Personal Developer Instance via the **Table API** (`PATCH /api/now/table/incident/{sys_id}`) and **Attachment API** (uploads PNG audit screenshots straight onto the ServiceNow ticket!).

---

## Quick Start on Windows (PowerShell)

```powershell
# 1. Unzip and enter the folder
cd servicenow-rpa-poc

# 2. One-click setup & launch (creates .venv, installs Playwright Chromium, starts both servers)
.\run_demo.ps1
```

## Emirates RPA Control Plane — High-Level Demo

This build includes a dynamic operations dashboard, live metrics, evidence-style policy Q&A, injection guards, and an OpenDashboards-compatible analytics export.

### Intelligence and security

- **Evidence-grounded RAG:** `/api/policy/ask` retrieves approved local policy text and returns source citations. Unknown questions return an insufficient-evidence response rather than inventing an answer.
- **SQL injection defense:** `/api/policy/ask` rejects SQL/operator patterns and script tags before processing.
- **Analytics:** `/api/analytics/export` exposes metrics and ticket/governance state for OpenDashboards, PostgreSQL/MCP adapters, or BI tools.
- **Audit controls:** PII masking, bearer verification, idempotency, kill switch, circuit breaker, and hash-chained logs remain active.

### Verification

```powershell
python -m pytest -q
python start_all.py
```

Open `http://127.0.0.1:8010` and test the live RAG panel, SQL-injection rejection, ticket automation, and governance controls.

### Free public hosting

For a PoC, use Render or Railway free-tier services. Render can deploy directly from this folder using `render.yaml`; Railway can use `Dockerfile` and `railway.json`. GitHub Pages alone cannot run this Python backend or Playwright browser automation.

Before public deployment:

1. Push the folder to a private/public GitHub repository.
2. Set `DEMO_MODE=true`, `PLAYWRIGHT_HEADLESS=true`, and a unique `TRIGGER_API_TOKEN` secret in the hosting provider.
3. Never expose real credentials or production ServiceNow data.
4. Confirm free-tier limits, sleeping behavior, storage, outbound network access, and Chromium availability.

No free tier is suitable for a real regulated production service without added persistence, authentication, secrets management, TLS, monitoring, backup, and audit retention.

## Manager-Ready RPA + ServiceNow POC

### What is implemented

- CSV alert/Excel-style trigger workflow
- Incident creation in demo mode or through the real ServiceNow Table API
- Incident number and system ID write-back to `rpa_output/created_incidents.csv`
- Bearer-trigger protection, idempotency, audit logs, and kill-switch governance
- API endpoint: `POST /api/rpa/incidents/process`

### What Venkat needs to approve

1. A ServiceNow PDI URL and integration account.
2. Permission to create/update Incident records through `/api/now/table/incident`.
3. Preferred authentication: PDI Basic Auth for the lab or OAuth for production.
4. The approved target trigger source: CSV, Excel, email, or shared inbox.
5. A Windows machine/VM for visible desktop RPA; API mode requires only Python and network access.

### Simple run steps

```powershell
cd C:\Users\Aman Dev\Downloads\Emirates-RPA-Control-Plane
python -m pip install -r requirements.txt
python start_all.py
```

Open `http://127.0.0.1:8010`, or call:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/api/rpa/incidents/process
```

The created incident numbers are written to `rpa_output/created_incidents.csv`.

---

## Public deployment

[Deploy the FastAPI backend to Render](https://dashboard.render.com/select-repo?type=web)

1. Select `aSinh07/Rpa-tool`.
2. Set runtime to Python.
3. Use build command `pip install -r requirements.txt && python -m playwright install chromium`.
4. Use start command `uvicorn backend.orchestrator:app --host 0.0.0.0 --port $PORT`.
5. Set `DEMO_MODE=true` for the public demo. Set PDI credentials only in Render Environment, never in GitHub.

GitHub Pages hosts the public interface. Render hosts the real API, Playwright runtime, incident store, signed webhooks, RAG endpoint, and PDI integration.

## Additional endpoints:

- `GET /api/incidents/persisted` — persistent incident ledger
- `GET /api/incidents/{sys_id}` — retrieve a demo or real PDI incident
- `POST /api/incidents/reset-demo` — reset the demo ledger
- `POST /api/webhooks/external-alert` — receive a signed external alert
- `POST /api/webhooks/simulate-alert` — generate a signed demo alert
