from pathlib import Path
from backend.persistent_store import POCStore


def test_persistent_store_round_trip(tmp_path: Path):
    store = POCStore(tmp_path / "state.json")
    store.add_incident({"incident_number": "INC0001", "status": "Created"})
    incidents = store.list_incidents()
    assert incidents[0]["incident_number"] == "INC0001"


def test_persistent_store_replaces_duplicate(tmp_path: Path):
    store = POCStore(tmp_path / "state.json")
    store.add_incident({"incident_number": "INC0001", "status": "Created"})
    store.add_incident({"incident_number": "INC0001", "status": "Resolved"})
    assert len(store.list_incidents()) == 1
    assert store.list_incidents()[0]["status"] == "Resolved"
