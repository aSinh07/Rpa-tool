"""CSV-to-ServiceNow incident RPA workflow.

The demo uses a CSV trigger and writes the ServiceNow incident number back to
an output CSV. In real mode, incidents are created through the Table API.
"""
from __future__ import annotations

import csv
import uuid
from pathlib import Path
from typing import Dict, Iterable, List


REQUIRED_COLUMNS = {"short_description", "urgency", "impact", "caller"}


def read_incidents(csv_path: Path) -> List[Dict[str, str]]:
    if not csv_path.exists():
        raise FileNotFoundError(f"Trigger CSV not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing))}")

        incidents = []
        for index, row in enumerate(reader, start=2):
            if not all(row.get(column, "").strip() for column in REQUIRED_COLUMNS):
                raise ValueError(f"Empty required value in CSV row {index}")
            incidents.append({column: row[column].strip() for column in REQUIRED_COLUMNS})
        return incidents


def write_results(csv_path: Path, results: Iterable[Dict[str, str]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["short_description", "urgency", "impact", "caller", "incident_number", "sys_id", "status"]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)


def demo_service_now_result(row: Dict[str, str]) -> Dict[str, str]:
    return {
        **row,
        "incident_number": f"INC{uuid.uuid4().int % 1000000:07d}",
        "sys_id": uuid.uuid4().hex,
        "status": "Created",
    }
