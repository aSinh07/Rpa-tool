import asyncio

from backend.config import Settings, LocalSecretVault
from backend.servicenow_client import ServiceNowClient


def test_create_demo_incident():
    settings = Settings(demo_mode=True, sn_instance_url="")
    client = ServiceNowClient(settings, LocalSecretVault(settings))
    assert isinstance(client._demo_tickets, dict)


def test_create_and_get_demo_incident():
    settings = Settings(demo_mode=True, sn_instance_url="")
    client = ServiceNowClient(settings, LocalSecretVault(settings))
    created = asyncio.run(client.create_incident("VPN issue", "2", "3", "IT Operations"))
    assert created["incident_number"].startswith("INC")
