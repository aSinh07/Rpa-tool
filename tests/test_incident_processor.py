from pathlib import Path
from backend.rpa_bot.incident_processor import read_incidents, demo_service_now_result, write_results


def test_csv_incident_processing(tmp_path: Path):
    source = tmp_path / "alerts.csv"
    source.write_text("short_description,urgency,impact,caller\nPrinter unavailable,2,3,Facilities\n", encoding="utf-8")
    rows = read_incidents(source)
    assert rows[0]["short_description"] == "Printer unavailable"


def test_demo_result_and_writeback(tmp_path: Path):
    row = {"short_description": "VPN issue", "urgency": "2", "impact": "3", "caller": "Helpdesk"}
    result = demo_service_now_result(row)
    output = tmp_path / "created.csv"
    write_results(output, [result])
    assert result["incident_number"].startswith("INC")
    assert "incident_number" in output.read_text(encoding="utf-8-sig")
