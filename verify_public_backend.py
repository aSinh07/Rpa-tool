"""Verify a local or Render-hosted Rpa-tool backend.
Usage:
  python verify_public_backend.py http://127.0.0.1:8010
  python verify_public_backend.py https://your-service.onrender.com
"""
from __future__ import annotations

import sys

import httpx


base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010").rstrip("/")

with httpx.Client(timeout=30.0) as client:
    health = client.get(base + "/healthz")
    print("health", health.status_code, health.json())

    rag = client.post(base + "/api/policy/ask", json={"question": "Why should retries be idempotent"})
    print("rag", rag.status_code, rag.json().get("confidence"), len(rag.json().get("citations", [])))

    incidents = client.post(base + "/api/rpa/incidents/process")
    print("incidents", incidents.status_code, incidents.json().get("count"))

    replay_payload = {
        "notificationId": "public-verification-001",
        "device": "Public-Verification-Device",
        "summary": "Public deployment verification",
        "urgency": "2",
        "impact": "3",
    }
    webhook = client.post(base + "/api/webhooks/simulate-alert", json=replay_payload)
    replay = client.post(base + "/api/webhooks/simulate-alert", json=replay_payload)
    print("webhook", webhook.status_code, webhook.json().get("status"))
    print("replay", replay.status_code, replay.json().get("status"))
