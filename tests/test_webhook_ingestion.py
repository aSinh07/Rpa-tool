import hashlib
import hmac

from backend.webhook_ingestion import AlertIngestor


def test_valid_webhook_signature():
    ingestor = AlertIngestor("demo-secret")
    body = b'{"notificationId":"alert-1","summary":"VPN unavailable"}'
    signature = hmac.new(b"demo-secret", body, hashlib.sha1).hexdigest()
    assert ingestor.verify_signature(body, signature)


def test_invalid_webhook_signature():
    ingestor = AlertIngestor("demo-secret")
    assert not ingestor.verify_signature(b'{"x":1}', "bad-signature")


def test_replay_is_blocked():
    ingestor = AlertIngestor()
    assert ingestor.accept_once("alert-1")
    assert not ingestor.accept_once("alert-1")


def test_alert_normalization():
    ingestor = AlertIngestor()
    normalized = ingestor.normalize({"notificationId":"n-10", "type":"Devices", "summary":"Offline", "data":{"notificationAttributes":{"deviceName":"Dubai-Edge-01"}}})
    assert "Dubai-Edge-01" in normalized["short_description"]
    assert "n-10" in normalized["description"]
