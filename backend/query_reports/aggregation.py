from collections import defaultdict
from datetime import datetime, timedelta, timezone

from backend.query_reports.risk_engine import calculate_cell_risk


def aggregate_reports(
    reports: list[dict],
    window_minutes: int = 120,
    now: datetime | None = None,
) -> dict:
    """
    Aggregate accepted outage reports by grid cell.
    Only reports inside the requested time window are included.
    Cooldown-lock records and invalid timestamps are ignored.
    """
    if window_minutes <= 0:
        raise ValueError("window_minutes must be greater than zero")

    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    cutoff = now - timedelta(minutes=window_minutes)
    cell_data = defaultdict(
        lambda: {
            "report_count": 0,
            "issue_type_counts": defaultdict(int),
            "latest_report_at": None,
        }
    )
    total_reports = 0

    for report in reports:
        if report.get("record_type") == "cooldown_lock":
            continue
        if report.get("status") != "accepted":
            continue

        reported_at = report.get("reported_at")
        if not isinstance(reported_at, str):
            continue

        try:
            timestamp = datetime.fromisoformat(reported_at)
        except ValueError:
            continue

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        else:
            timestamp = timestamp.astimezone(timezone.utc)

        if timestamp < cutoff or timestamp > now:
            continue

        grid_cell = report.get("grid_cell")
        issue_type = report.get("issue_type")
        if not isinstance(grid_cell, str) or not grid_cell:
            continue
        if not isinstance(issue_type, str) or not issue_type:
            continue

        data = cell_data[grid_cell]
        data["report_count"] += 1
        data["issue_type_counts"][issue_type] += 1
        if (
            data["latest_report_at"] is None
            or timestamp > data["latest_report_at"]
        ):
            data["latest_report_at"] = timestamp
        total_reports += 1

    grid_cells = []
    for grid_cell, data in cell_data.items():
        latest_report_at = data["latest_report_at"]
        latest_report_age_minutes = max(
            0,
            (now - latest_report_at).total_seconds() / 60,
        )
        outage_count = data["issue_type_counts"].get(
            "power_outage", 0
        )
        voltage_count = data["issue_type_counts"].get(
            "voltage_fluctuation", 0
        )
        risk = calculate_cell_risk(
            report_count=data["report_count"],
            outage_count=outage_count,
            voltage_count=voltage_count,
            latest_report_age_minutes=latest_report_age_minutes,
        )
        grid_cells.append({
            "grid_cell": grid_cell,
            "report_count": data["report_count"],
            "issue_type_counts": dict(data["issue_type_counts"]),
            "latest_report_at": latest_report_at.isoformat(),
            **risk,
        })

    grid_cells.sort(
        key=lambda item: (
            -item["report_count"],
            item["grid_cell"],
        )
    )

    return {
        "window_minutes": window_minutes,
        "total_reports": total_reports,
        "affected_cells": len(grid_cells),
        "grid_cells": grid_cells,
    }
