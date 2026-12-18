from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from backend.report_ingest import router as report_module


@pytest.fixture
def mock_table():
    with patch.object(report_module, "reports_table") as table:
        yield table


@pytest.fixture
def sample_report():
    return report_module.ReportCreate(
        locality_id="bijliradar-test",
        grid_cell="T1",
        issue_type="power_outage",
        description="Test report",
    )


def test_first_report_is_accepted(mock_table, sample_report):
    mock_table.meta.client.transact_write_items.return_value = {}

    result = report_module.create_report(sample_report)

    assert result["success"] is True
    assert result["report"]["grid_cell"] == "T1"
    mock_table.meta.client.transact_write_items.assert_called_once()


def test_active_lock_returns_409(mock_table, sample_report):
    mock_table.meta.client.transact_write_items.side_effect = (
        report_module.ClientError(
            {"Error": {"Code": "TransactionCanceledException"}},
            "TransactWriteItems",
        )
    )

    mock_table.get_item.return_value = {
        "Item": {
            "expires_at": 9999999999,
        }
    }

    with pytest.raises(HTTPException) as exc:
        report_module.create_report(sample_report)

    assert exc.value.status_code == 409
    mock_table.get_item.assert_called_once()


def test_lock_lookup_failure_returns_503(mock_table, sample_report):
    mock_table.meta.client.transact_write_items.side_effect = (
        report_module.ClientError(
            {"Error": {"Code": "TransactionCanceledException"}},
            "TransactWriteItems",
        )
    )

    mock_table.get_item.side_effect = report_module.ClientError(
        {"Error": {"Code": "AccessDeniedException"}},
        "GetItem",
    )

    with pytest.raises(HTTPException) as exc:
        report_module.create_report(sample_report)

    assert exc.value.status_code == 503


def test_expired_lock_is_not_active(mock_table):
    mock_table.get_item.return_value = {
        "Item": {
            "expires_at": 1,
        }
    }

    result = report_module.has_active_cooldown_lock(
        "bijliradar-test",
        "T1",
    )

    assert result is False
    mock_table.get_item.assert_called_once()


def test_expired_lock_allows_new_report(mock_table, sample_report):
    mock_table.meta.client.transact_write_items.return_value = {}

    result = report_module.create_report(sample_report)

    assert result["success"] is True
    transaction = (
        mock_table.meta.client.transact_write_items.call_args.kwargs
    )["TransactItems"]
    assert len(transaction) == 2
    lock_put = transaction[1]["Put"]
    assert lock_put["ConditionExpression"] == (
        "attribute_not_exists(locality_id) OR #expiry <= :now"
    )
    assert lock_put["Item"]["expires_at"] > 0
    assert isinstance(lock_put["Item"]["expires_at"], int)
    assert set(lock_put["ExpressionAttributeValues"]) == {":now"}
    assert lock_put["ExpressionAttributeValues"][":now"] > 0
    assert lock_put["ExpressionAttributeNames"] == {
        "#expiry": "expires_at"
    }


def test_get_reports_paginates_and_filters_cooldown_locks(mock_table):
    first_report = {"report_id": "report-1", "grid_cell": "T1"}
    second_report = {"report_id": "report-2", "grid_cell": "T2"}
    mock_table.query.side_effect = [
        {
            "Items": [
                first_report,
                {"record_type": "cooldown_lock", "grid_cell": "T1"},
            ],
            "LastEvaluatedKey": {
                "locality_id": "bijliradar-test",
                "report_key": "page-2",
            },
        },
        {
            "Items": [second_report],
        },
    ]

    result = report_module.get_reports("bijliradar-test")

    assert result == {
        "locality_id": "bijliradar-test",
        "count": 2,
        "reports": [first_report, second_report],
    }
    assert mock_table.query.call_count == 2
    assert mock_table.query.call_args_list[1].kwargs["ExclusiveStartKey"] == {
        "locality_id": "bijliradar-test",
        "report_key": "page-2",
    }


def test_grid_summary_aggregates_pages_and_assigns_status(mock_table):
    now = datetime.now(timezone.utc)
    first_report = {
        "report_id": "report-1",
        "grid_cell": "T1",
        "issue_type": "power_outage",
        "reported_at": (now - timedelta(minutes=30)).isoformat(),
        "status": "accepted",
    }
    second_report = {
        "report_id": "report-2",
        "grid_cell": "T1",
        "issue_type": "power_outage",
        "reported_at": (now - timedelta(minutes=20)).isoformat(),
        "status": "accepted",
    }
    third_report = {
        "report_id": "report-3",
        "grid_cell": "B2",
        "issue_type": "voltage_fluctuation",
        "reported_at": (now - timedelta(minutes=45)).isoformat(),
        "status": "accepted",
    }
    mock_table.query.side_effect = [
        {
            "Items": [
                first_report,
                {"record_type": "cooldown_lock", "grid_cell": "T1"},
            ],
            "LastEvaluatedKey": {
                "locality_id": "bijliradar-test",
                "report_key": "page-2",
            },
        },
        {
            "Items": [second_report, third_report],
        },
    ]

    result = report_module.get_grid_summary("bijliradar-test")

    assert result["locality_id"] == "bijliradar-test"
    assert result["window_hours"] == 2
    assert result["total_reports"] == 3
    assert result["affected_cells"] == 2
    assert result["grid_cells"] == [
        {
            "grid_cell": "T1",
            "report_count": 2,
            "issue_type_counts": {"power_outage": 2},
            "latest_report_at": second_report["reported_at"],
            "risk_score": 90,
            "risk_level": "critical",
            "confidence": "medium",
            "status": "danger",
        },
        {
            "grid_cell": "B2",
            "report_count": 1,
            "issue_type_counts": {"voltage_fluctuation": 1},
            "latest_report_at": third_report["reported_at"],
            "risk_score": 35,
            "risk_level": "moderate",
            "confidence": "low",
            "status": "warning",
        },
    ]
    assert mock_table.query.call_count == 2
    assert mock_table.query.call_args_list[1].kwargs["ExclusiveStartKey"] == {
        "locality_id": "bijliradar-test",
        "report_key": "page-2",
    }
