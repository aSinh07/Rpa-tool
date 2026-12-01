/**
 * ServiceNow Business Rule: Trigger RPA Access Provisioning Bot
 * Table: incident (or sc_req_item)
 * When: After Insert / Update
 * Filter Condition: Short description contains "Access Request" AND State is "In Progress"
 *
 * Works with EITHER:
 *  - This Python FastAPI Orchestrator (exposed via ngrok / Azure Container Apps)
 *  - Microsoft Power Automate HTTP Request Trigger (OAuth2 / Entra ID locked)
 */
(function executeRule(current, previous /*null when async*/) {
    try {
        var r = new sn_ws.RESTMessageV2('PowerAutomate_RPA_Trigger', 'Default POST');
        r.setRequestHeader('Content-Type', 'application/json');
        // Replace with Entra ID OAuth2 token or vaulted Bearer token
        r.setRequestHeader('Authorization', 'Bearer ' + gs.getProperty('rpa.orchestrator.token'));

        var payload = {
            sys_id: current.getUniqueValue(),
            number: current.getValue('number'),
            requester_name: current.caller_id.getDisplayValue() || 'Unknown User',
            requested_for_email: current.caller_id.email.toString() || 'user@company.com',
            application_name: 'Legacy Finance ERP',
            access_role: 'Read-Only Analyst',
            channel: 'desktop_rpa',
            table: current.getTableName()
        };

        r.setRequestBody(JSON.stringify(payload));
        var response = r.execute();
        var status = response.getStatusCode();

        if (status >= 200 && status < 300) {
            gs.info('[RPA Integration] Trigger succeeded for ' + current.getValue('number') + ' (HTTP ' + status + ')');
        } else {
            gs.error('[RPA Integration] Trigger rejected for ' + current.getValue('number') + ' (HTTP ' + status + '): ' + response.getBody());
        }
    } catch (ex) {
        gs.error('[RPA Integration] Exception calling RPA trigger: ' + ex.message);
    }
})(current, previous);
