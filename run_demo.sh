#!/usr/bin/env bash
set -euo pipefail

echo "=== Setting up ServiceNow <-> RPA Integration Live PoC ==="
[ -f ".env" ] || cp .env.example .env
[ -d ".venv" ] || python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python start_all.py
