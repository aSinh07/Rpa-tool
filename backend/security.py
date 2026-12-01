"""Security, Privacy, and Blast-Radius Controls aligned to ISO 27001:2022.

Implements:
- A.5.34 / A.8.11: PII Masking (Secure Inputs / Outputs)
- A.8.5 / A.8.20: Locked HTTP Trigger Authentication
- A.5.26 / A.8.16: Blast-Radius Circuit Breaker & Emergency Kill Switch
- Integrity: Idempotency Store to prevent duplicate provisioning on ticket retries
"""
from __future__ import annotations

import hmac
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


EMAIL_RE = re.compile(r"([a-zA-Z0-9_.+-])([a-zA-Z0-9_.+-]*)(@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)")


def mask_email(value: str) -> str:
    """Mask email addresses for logs while preserving troubleshooting utility."""
    if not value or "@" not in value:
        return value
    return EMAIL_RE.sub(lambda m: f"{m.group(1)}***{m.group(3)}", value)


def sanitize_payload(payload: Dict[str, Any], mask_pii: bool = True) -> Dict[str, Any]:
    """Return a log-safe copy of a payload with secrets redacted and PII masked."""
    secret_keys = {"password", "secret", "token", "api_key", "authorization", "credential"}
    pii_keys = {"requested_for_email", "email", "user_email", "phone", "ssn"}
    sanitized: Dict[str, Any] = {}
    for k, v in payload.items():
        lower = k.lower()
        if any(sk in lower for sk in secret_keys):
            sanitized[k] = "********"
        elif mask_pii and isinstance(v, str) and (lower in pii_keys or "@" in v):
            sanitized[k] = mask_email(v)
        elif isinstance(v, dict):
            sanitized[k] = sanitize_payload(v, mask_pii=mask_pii)
        else:
            sanitized[k] = v
    return sanitized


def verify_trigger_token(provided_header: Optional[str], expected_token: str) -> bool:
    """Constant-time Bearer token check (prevents default 'Anyone' open webhooks)."""
    if not provided_header:
        return False
    prefix = "Bearer "
    if not provided_header.startswith(prefix):
        return False
    token = provided_header[len(prefix):].strip()
    return hmac.compare_digest(token, expected_token)


@dataclass
class GovernanceGuard:
    """Runtime guard enforcing Kill Switch, Circuit Breaker, and Idempotency."""

    max_actions_per_hour: int = 5
    kill_switch_active: bool = False
    circuit_breaker_tripped: bool = False
    _timestamps: deque = field(default_factory=deque)
    _processed_tickets: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _prune_old_timestamps(self, now: float) -> None:
        cutoff = now - 3600.0
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

    def set_kill_switch(self, active: bool) -> None:
        with self._lock:
            self.kill_switch_active = active

    def reset_circuit_breaker(self) -> None:
        with self._lock:
            self.circuit_breaker_tripped = False
            self._timestamps.clear()

    def check_idempotency(self, sys_id: str) -> Optional[Dict[str, Any]]:
        """Return prior execution record if this ticket sys_id was already fulfilled."""
        with self._lock:
            return self._processed_tickets.get(sys_id)

    def record_success(self, sys_id: str, result: Dict[str, Any]) -> None:
        with self._lock:
            self._processed_tickets[sys_id] = result

    def check_and_consume_quota(self) -> tuple[bool, str]:
        """Enforce kill switch and rolling-hour blast-radius limit."""
        with self._lock:
            if self.kill_switch_active:
                return False, "EMERGENCY_KILL_SWITCH_ACTIVE"
            now = time.time()
            self._prune_old_timestamps(now)
            if self.circuit_breaker_tripped or len(self._timestamps) >= self.max_actions_per_hour:
                self.circuit_breaker_tripped = True
                return (
                    False,
                    f"CIRCUIT_BREAKER_TRIPPED (limit {self.max_actions_per_hour}/hour reached)",
                )
            self._timestamps.append(now)
            return True, "ALLOWED"

    def status(self) -> Dict[str, Any]:
        with self._lock:
            self._prune_old_timestamps(time.time())
            return {
                "kill_switch_active": self.kill_switch_active,
                "circuit_breaker_tripped": self.circuit_breaker_tripped,
                "actions_last_hour": len(self._timestamps),
                "max_actions_per_hour": self.max_actions_per_hour,
                "idempotent_tickets_cached": len(self._processed_tickets),
            }
