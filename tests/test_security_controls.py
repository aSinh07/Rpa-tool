"""Unit tests verifying ISO 27001:2022 security & governance controls."""
import unittest
from backend.security import GovernanceGuard, mask_email, sanitize_payload, verify_trigger_token


class TestSecurityControls(unittest.TestCase):
    def test_pii_masking_and_secret_redaction(self):
        self.assertEqual(mask_email("priya.sharma@company.com"), "p***@company.com")
        sanitized = sanitize_payload(
            {
                "requested_for_email": "priya.sharma@company.com",
                "bot_password": "SuperSecretPassword!",
                "application_name": "Legacy Finance ERP",
            },
            mask_pii=True,
        )
        self.assertEqual(sanitized["requested_for_email"], "p***@company.com")
        self.assertEqual(sanitized["bot_password"], "********")
        self.assertEqual(sanitized["application_name"], "Legacy Finance ERP")

    def test_trigger_token_lockdown(self):
        self.assertTrue(verify_trigger_token("Bearer secret-123", "secret-123"))
        self.assertFalse(verify_trigger_token("Bearer wrong", "secret-123"))
        self.assertFalse(verify_trigger_token(None, "secret-123"))
        self.assertFalse(verify_trigger_token("secret-123", "secret-123"))

    def test_idempotency_guard(self):
        guard = GovernanceGuard(max_actions_per_hour=5)
        self.assertIsNone(guard.check_idempotency("sys-1"))
        guard.record_success("sys-1", {"status": "PROVISIONED"})
        self.assertEqual(guard.check_idempotency("sys-1")["status"], "PROVISIONED")

    def test_circuit_breaker_and_kill_switch(self):
        guard = GovernanceGuard(max_actions_per_hour=2)
        self.assertTrue(guard.check_and_consume_quota()[0])
        self.assertTrue(guard.check_and_consume_quota()[0])
        allowed, reason = guard.check_and_consume_quota()
        self.assertFalse(allowed)
        self.assertIn("CIRCUIT_BREAKER_TRIPPED", reason)

        guard.reset_circuit_breaker()
        guard.set_kill_switch(True)
        allowed, reason = guard.check_and_consume_quota()
        self.assertFalse(allowed)
        self.assertEqual(reason, "EMERGENCY_KILL_SWITCH_ACTIVE")


if __name__ == "__main__":
    unittest.main()
