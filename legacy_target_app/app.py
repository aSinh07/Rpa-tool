"""Simulated Legacy 'Finance & HR ERP' Application (No REST API).

Built intentionally as a classic form-driven web portal so your boss can watch
the RPA bot visually log in, fill fields, click Submit, and capture screenshot evidence.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from backend.config import get_settings

app = FastAPI(title="Legacy Finance & HR ERP Portal (No API)")

PROVISIONED_USERS: List[Dict[str, str]] = []
ACTIVE_SESSIONS: set[str] = set()

BASE_CSS = """
<style>
  body { font-family: 'Segoe UI', Tahoma, sans-serif; background: #eef2f6; margin: 0; color: #1e293b; }
  .topbar { background: #1e3a5f; color: #fff; padding: 14px 28px; display: flex; justify-content: space-between; align-items: center; }
  .badge { background: #f59e0b; color: #111827; padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
  .container { max-width: 820px; margin: 32px auto; background: #fff; border-radius: 10px; padding: 28px; box-shadow: 0 4px 16px rgba(15,23,42,.08); }
  label { display: block; font-weight: 600; margin-top: 14px; font-size: 14px; }
  input, select { width: 100%; padding: 10px 12px; margin-top: 6px; border: 1px solid #cbd5e1; border-radius: 6px; box-sizing: border-box; font-size: 14px; }
  button { margin-top: 20px; background: #0f766e; color: #fff; border: none; padding: 11px 20px; border-radius: 6px; font-size: 15px; font-weight: 600; cursor: pointer; }
  button:hover { background: #115e59; }
  .banner { background: #dcfce7; border: 1px solid #16a34a; color: #14532d; padding: 14px; border-radius: 8px; margin-bottom: 18px; font-weight: 600; }
  .error { background: #fee2e2; border: 1px solid #dc2626; color: #7f1d1d; padding: 12px; border-radius: 8px; margin-bottom: 16px; }
  table { width: 100%; border-collapse: collapse; margin-top: 24px; font-size: 13px; }
  th, td { border-bottom: 1px solid #e2e8f0; text-align: left; padding: 10px 8px; }
  th { background: #f8fafc; color: #475569; }
</style>
"""


@app.get("/", response_class=RedirectResponse)
def root():
    return RedirectResponse(url="/login")


@app.get("/login", response_class=HTMLResponse)
def login_page(error: str = ""):
    err_html = f'<div class="error">{error}</div>' if error else ""
    return f"""
    <!doctype html><html><head><title>Legacy ERP Login</title>{BASE_CSS}</head>
    <body>
      <div class="topbar">
        <div><strong>ACME Legacy ERP v4.2</strong> — Internal Admin Console</div>
        <span class="badge">NO API / UI-ONLY SYSTEM</span>
      </div>
      <div class="container" style="max-width: 440px;">
        <h2>Service Account Sign-In</h2>
        <p style="color:#64748b;font-size:13px;">Internal legacy portal requiring interactive login for user access provisioning.</p>
        {err_html}
        <form method="post" action="/login">
          <label for="username">Admin / Bot Username</label>
          <input id="username" name="username" type="text" required placeholder="rpa.svc.account" />
          <label for="password">Password</label>
          <input id="password" name="password" type="password" required />
          <button id="login-btn" type="submit">Sign In to Legacy ERP</button>
        </form>
      </div>
    </body></html>
    """


@app.post("/login")
def login_submit(username: str = Form(...), password: str = Form(...)):
    settings = get_settings()
    if username == settings.legacy_erp_bot_username and password == settings.legacy_erp_bot_password:
        ACTIVE_SESSIONS.add(username)
        resp = RedirectResponse(url="/dashboard", status_code=303)
        resp.set_cookie("erp_user", username, httponly=True)
        return resp
    return RedirectResponse(url="/login?error=Invalid+credentials", status_code=303)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, msg: str = ""):
    user = request.cookies.get("erp_user")
    if not user or user not in ACTIVE_SESSIONS:
        return RedirectResponse(url="/login")

    banner = f'<div id="provision-confirmation" class="banner">{msg}</div>' if msg else ""
    rows = "".join(
        f"<tr><td>{u['ticket']}</td><td>{u['name']}</td><td>{u['email']}</td>"
        f"<td>{u['module']}</td><td>{u['role']}</td><td>{u['timestamp']}</td></tr>"
        for u in reversed(PROVISIONED_USERS)
    )
    if not rows:
        rows = '<tr><td colspan="6" style="color:#94a3b8;text-align:center;">No accounts provisioned yet.</td></tr>'

    return f"""
    <!doctype html><html><head><title>Legacy ERP — User Provisioning</title>{BASE_CSS}</head>
    <body>
      <div class="topbar">
        <div><strong>ACME Legacy ERP v4.2</strong> — User Access Management</div>
        <div>Signed in as: <strong>{user}</strong></div>
      </div>
      <div class="container">
        <h2>Provision Application Access</h2>
        {banner}
        <form method="post" action="/provision">
          <label for="ticket-number">ServiceNow Reference Ticket</label>
          <input id="ticket-number" name="ticket_number" type="text" required placeholder="RITM0010001" />
          <label for="full-name">Employee Full Name</label>
          <input id="full-name" name="full_name" type="text" required />
          <label for="user-email">Corporate Email</label>
          <input id="user-email" name="user_email" type="email" required />
          <label for="module-select">Legacy Application Module</label>
          <select id="module-select" name="module">
            <option>Legacy Finance ERP</option>
            <option>HR Payroll Portal</option>
            <option>ISMS Compliance Vault</option>
          </select>
          <label for="role-select">Access Role (Least Privilege)</label>
          <select id="role-select" name="role">
            <option>Read-Only Analyst</option>
            <option>Standard Operator</option>
            <option>Auditor</option>
          </select>
          <button id="provision-submit-btn" type="submit">Grant Access in Legacy ERP</button>
        </form>

        <h3 style="margin-top:32px;">Active ERP User Directory</h3>
        <table>
          <thead>
            <tr><th>Ticket</th><th>Name</th><th>Email</th><th>Module</th><th>Role</th><th>Provisioned (UTC)</th></tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </body></html>
    """


@app.post("/provision")
def provision_user(
    request: Request,
    ticket_number: str = Form(...),
    full_name: str = Form(...),
    user_email: str = Form(...),
    module: str = Form(...),
    role: str = Form(...),
):
    user = request.cookies.get("erp_user")
    if not user or user not in ACTIVE_SESSIONS:
        return RedirectResponse(url="/login", status_code=303)

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    PROVISIONED_USERS.append(
        {
            "ticket": ticket_number,
            "name": full_name,
            "email": user_email,
            "module": module,
            "role": role,
            "timestamp": ts,
        }
    )
    confirmation = f"SUCCESS: Provisioned {full_name} in {module} as {role} (Ref: {ticket_number}) at {ts}"
    from urllib.parse import quote_plus
    return RedirectResponse(url=f"/dashboard?msg={quote_plus(confirmation)}", status_code=303)
