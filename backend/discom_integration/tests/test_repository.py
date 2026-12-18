from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from backend.discom_integration.identity import generate_event_id
from backend.discom_integration.repository import save_discom_event
from backend.discom_integration.schemas import DiscomEvent


@pytest.fixture
def mock_table():
    return MagicMock()


@pytest.fixture
def sample_event():
    return DiscomEvent(
        provider="ProviderA",
        provider_event_id="EVT-1001",
        locality_id="bijliradar-test",
        affected_grid_cells=["A3", "B2"],
        event_type="power_outage",
        status="ongoing",
        scheduled_start="2026-12-18T18:00:00+05:30",
        scheduled_end="2026-12-18T20:00:00+05:30",
        description="Test outage",
        source_url="https://example.com/outage/EVT-1001",
    )


def make_client_error(error_code: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": error_code}},
        "PutItem",
    )


def test_creates_new_event(mock_table, sample_event):
    mock_table.put_item.return_value = {}

    result = save_discom_event(sample_event, mock_table)

    assert result["action"] == "created"
    assert result["event"]["locality_id"] == "bijliradar-test"
    assert result["event"]["provider_event_id"] == "EVT-1001"
    assert result["event"]["event_id"]
    assert result["event"]["created_at"] == result["event"]["updated_at"]

    mock_table.put_item.assert_called_once()
    mock_table.update_item.assert_not_called()

    put_args = mock_table.put_item.call_args.kwargs

    assert put_args["ConditionExpression"] == (
        "attribute_not_exists(locality_id) "
        "AND attribute_not_exists(event_id)"
    )


def test_updates_existing_event(mock_table, sample_event):
    mock_table.put_item.side_effect = make_client_error(
        "ConditionalCheckFailedException"
    )

    mock_table.update_item.return_value = {
        "Attributes": {
            "locality_id": "bijliradar-test",
            "status": "restored",
            "created_at": "2026-12-18T18:00:00+05:30",
        }
    }

    result = save_discom_event(sample_event, mock_table)

    assert result["action"] == "updated"
    assert result["event"]["status"] == "restored"

    mock_table.put_item.assert_called_once()
    mock_table.update_item.assert_called_once()

    update_args = mock_table.update_item.call_args.kwargs

    assert update_args["Key"]["locality_id"] == "bijliradar-test"
    assert update_args["Key"]["event_id"] == generate_event_id(sample_event)

    assert update_args["ReturnValues"] == "ALL_NEW"
    assert "created_at" not in update_args["ExpressionAttributeNames"].values()


def test_unexpected_dynamodb_error_is_propagated(
    mock_table,
    sample_event,
):
    error = make_client_error("AccessDeniedException")
    mock_table.put_item.side_effect = error

    with pytest.raises(ClientError) as exc:
        save_discom_event(sample_event, mock_table)

    assert exc.value is error
    mock_table.update_item.assert_not_called()


def test_disappearing_event_is_not_recreated(
    mock_table,
    sample_event,
):
    mock_table.put_item.side_effect = make_client_error(
        "ConditionalCheckFailedException"
    )

    update_error = ClientError(
        {"Error": {"Code": "ConditionalCheckFailedException"}},
        "UpdateItem",
    )
    mock_table.update_item.side_effect = update_error

    with pytest.raises(ClientError) as exc:
        save_discom_event(sample_event, mock_table)

    assert exc.value is update_error
    mock_table.put_item.assert_called_once()
    mock_table.update_item.assert_called_once()

    update_args = mock_table.update_item.call_args.kwargs

    assert update_args["ConditionExpression"] == (
        "attribute_exists(locality_id) "
        "AND attribute_exists(event_id)"
    )


def test_duplicate_ingestion_uses_same_event_key(
    mock_table,
    sample_event,
):
    mock_table.put_item.side_effect = make_client_error(
        "ConditionalCheckFailedException"
    )
    mock_table.update_item.return_value = {"Attributes": {}}

    first_id = save_discom_event(sample_event, mock_table)
    second_id = save_discom_event(sample_event, mock_table)

    first_key = mock_table.update_item.call_args_list[0].kwargs["Key"]
    second_key = mock_table.update_item.call_args_list[1].kwargs["Key"]

    assert first_id["action"] == "updated"
    assert second_id["action"] == "updated"
    assert first_key == second_key
