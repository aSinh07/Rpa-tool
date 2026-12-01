# Mapping PoC Bot to Microsoft Power Automate (Cloud + Desktop)

When migrating this working PoC from local Playwright to Microsoft Power Automate in your tenant:

1. **HTTP Trigger Lockdown (`A.8.5 / A.8.20`):**
   - Add **When an HTTP request is received** and paste `http_trigger_schema.json`.
   - Set **Who can trigger the flow** to **Specific users in my tenant** (restricted to your ServiceNow Entra ID App Registration).
   - Under **Settings**, enable **Secure Inputs** and **Secure Outputs** to mask PII in run history.
2. **Azure Key Vault (`A.5.17`):**
   - Replace `LocalSecretVault` with Power Platform Environment Variables backed by **Azure Key Vault**.
3. **API-First Branch vs Desktop Flow Branch:**
   - Use a **Condition** on `channel`:
     - `api_first`: Call **Microsoft Entra ID → Add user to group**.
     - `desktop_rpa`: Call **Desktop flows → Run a flow built with Power Automate for desktop** targeting `Legacy_ERP_Provisioning`.
4. **ServiceNow Write-Back & Teams Alert:**
   - Call **ServiceNow → Update Record** (`Record Type: Incident`, `System ID: sys_id`, `State: Resolved`, `Work notes: ...`).
   - Call **Microsoft Teams → Post message in a chat or channel**.
