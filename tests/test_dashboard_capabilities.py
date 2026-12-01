from backend.dashboard_capabilities import DashboardCapabilities


def test_connect_supported_source():
    assert DashboardCapabilities().connect("service_now")["connected"] is True


def test_connect_unknown_source():
    assert DashboardCapabilities().connect("unknown")["connected"] is False


def test_conversational_ticket_query():
    result = DashboardCapabilities().conversational_query("How many tickets are fulfilled", {"metrics": {"successful_runs": 7}})
    assert "7" in result["answer"]


def test_share_and_retrieve():
    capabilities = DashboardCapabilities()
    shared = capabilities.share({"title": "Operations"}, "view")
    assert capabilities.get_shared(shared["token"])["mode"] == "view"


def test_status_filter():
    state = {"tickets": [{"state": "Resolved"}, {"state": "Failed"}]}
    filtered = DashboardCapabilities().apply_filter(state, "resolved")
    assert len(filtered["tickets"]) == 1


def test_targeted_update():
    result = DashboardCapabilities().targeted_update({"metrics": {"avg_fulfillment_seconds": 2.5}}, "latency")
    assert result["value"]["avg_fulfillment_seconds"] == 2.5
