# OpenDashboards Integration

The project implements the seven OpenDashboards-style capabilities locally:

1. **Connect:** supported ServiceNow, RPA evidence, SIEM, MCP, and PostgreSQL sources.
2. **Build:** conversational and widget-based dashboard generation.
3. **Share:** demo view/edit share links.
4. **Trace sources:** source and field provenance for every dashboard widget.
5. **Conversational:** plain-language summaries for tickets, latency, quota, and security.
6. **Interactive:** status filtering across ticket collections.
7. **Live updates:** automatic 4-second refresh plus targeted widget updates.

Production OpenDashboards connection requires an OpenDashboards/OpenUI account and API credentials. This demo provides local adapters and an analytics export so the dashboard can be connected without exposing credentials in the browser.
