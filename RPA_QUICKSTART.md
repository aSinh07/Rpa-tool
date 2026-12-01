# ServiceNow RPA POC Quick Start

## 1. Demo sandbox

1. Install dependencies: `python -m pip install -r requirements.txt`
2. Start the demo: `python start_all.py`
3. Open `http://127.0.0.1:8010`.
4. Place alert rows in `rpa_triggers/alerts.csv`.
5. Trigger `POST /api/rpa/incidents/process`.

The demo creates incident records locally and writes `rpa_output/created_incidents.csv`.

## 2. Real ServiceNow PDI

Set these environment variables:

```text
DEMO_MODE=false
SN_INSTANCE_URL=https://your-instance.service-now.com
SN_AUTH_MODE=basic
SN_USERNAME=integration.user
SN_PASSWORD=your-password
```

Basic authentication is suitable only for a PDI lab. Production deployments should use OAuth or an approved integration identity.

## 3. API workflow

- Read CSV rows.
- `POST /api/now/table/incident` for every approved row.
- Capture `result.number` and `result.sys_id`.
- Write incident numbers back to the output CSV.
