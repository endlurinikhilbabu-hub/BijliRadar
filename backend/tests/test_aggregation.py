from datetime import datetime, timedelta, timezone

import pytest

from backend.query_reports.aggregation import aggregate_reports


@pytest.fixture
def fixed_now():
    return datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def make_report(cell, issue_type, reported_at, status="accepted"):
    return {
        "grid_cell": cell,
        "issue_type": issue_type,
        "reported_at": reported_at.isoformat(),
        "status": status,
    }


def test_aggregates_reports_by_grid_cell(fixed_now):
    reports = [
        make_report("T1", "power_outage", fixed_now - timedelta(minutes=10)),
        make_report("T1", "power_outage", fixed_now - timedelta(minutes=5)),
        make_report(
            "B2",
            "voltage_fluctuation",
            fixed_now - timedelta(minutes=3),
        ),
    ]

    result = aggregate_reports(reports, now=fixed_now)

    assert result["total_reports"] == 3
    assert result["affected_cells"] == 2
    assert result["grid_cells"][0]["grid_cell"] == "T1"
    assert result["grid_cells"][0]["report_count"] == 2
    assert result["window_minutes"] == 120
    t1 = next(
        cell
        for cell in result["grid_cells"]
        if cell["grid_cell"] == "T1"
    )
    assert t1["issue_type_counts"] == {
        "power_outage": 2
    }
    assert t1["risk_score"] == 100
    assert t1["risk_level"] == "critical"
    assert t1["confidence"] == "medium"
    assert t1["latest_report_at"] == (
        fixed_now - timedelta(minutes=5)
    ).isoformat()
    b2 = next(
        cell
        for cell in result["grid_cells"]
        if cell["grid_cell"] == "B2"
    )
    assert b2["issue_type_counts"] == {
        "voltage_fluctuation": 1
    }
    assert b2["risk_score"] == 55
    assert b2["risk_level"] == "moderate"
    assert b2["confidence"] == "low"


def test_ignores_locks_invalid_timestamps_and_out_of_window_reports(fixed_now):
    reports = [
        make_report("T1", "power_outage", fixed_now - timedelta(minutes=10)),
        {
            "record_type": "cooldown_lock",
            "grid_cell": "T2",
            "issue_type": "power_outage",
            "reported_at": fixed_now.isoformat(),
            "status": "accepted",
        },
        {
            "grid_cell": "T3",
            "issue_type": "power_outage",
            "reported_at": "not-a-timestamp",
            "status": "accepted",
        },
        make_report("T4", "power_outage", fixed_now - timedelta(minutes=121)),
        make_report(
            "T5",
            "power_outage",
            fixed_now - timedelta(minutes=2),
            status="rejected",
        ),
    ]

    result = aggregate_reports(reports, now=fixed_now)

    assert result["total_reports"] == 1
    assert result["affected_cells"] == 1
    assert result["grid_cells"][0]["grid_cell"] == "T1"


def test_rejects_non_positive_window(fixed_now):
    with pytest.raises(ValueError, match="window_minutes must be greater than zero"):
        aggregate_reports([], window_minutes=0, now=fixed_now)
