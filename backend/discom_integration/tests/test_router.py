from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.discom_integration import router as discom_router


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(discom_router.router)

    mock_table = MagicMock()

    app.dependency_overrides[
        discom_router.get_discom_table
    ] = lambda: mock_table

    client = TestClient(app)

    yield client, mock_table

    app.dependency_overrides.clear()


def test_list_discom_events_returns_expected_response(
    client,
    monkeypatch,
):
    test_client, mock_table = client

    expected_events = [
        {
            "locality_id": "kadiri-central",
            "event_id": "event-1",
            "status": "ongoing",
        }
    ]

    def mock_get_events(locality_id, table, status=None):
        assert locality_id == "kadiri-central"
        assert table is mock_table
        assert status is None
        return expected_events

    monkeypatch.setattr(
        discom_router,
        "get_discom_events",
        mock_get_events,
    )

    response = test_client.get(
        "/discom/events",
        params={"locality_id": "kadiri-central"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "locality_id": "kadiri-central",
        "count": 1,
        "events": expected_events,
    }


def test_list_discom_events_passes_status_filter(
    client,
    monkeypatch,
):
    test_client, mock_table = client

    expected_events = [
        {
            "locality_id": "kadiri-central",
            "event_id": "event-2",
            "status": "ongoing",
        }
    ]

    def mock_get_events(locality_id, table, status=None):
        assert locality_id == "kadiri-central"
        assert table is mock_table
        assert status == "ongoing"
        return expected_events

    monkeypatch.setattr(
        discom_router,
        "get_discom_events",
        mock_get_events,
    )

    response = test_client.get(
        "/discom/events",
        params={
            "locality_id": "kadiri-central",
            "status": "ongoing",
        },
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["events"] == expected_events


def test_list_discom_events_rejects_invalid_status(client):
    test_client, _ = client

    response = test_client.get(
        "/discom/events",
        params={
            "locality_id": "kadiri-central",
            "status": "unknown",
        },
    )

    assert response.status_code == 422


def test_list_discom_events_rejects_invalid_locality(client):
    test_client, _ = client

    response = test_client.get(
        "/discom/events",
        params={"locality_id": "x"},
    )

    assert response.status_code == 422


def test_list_discom_events_handles_dynamodb_error(
    client,
    monkeypatch,
):
    test_client, mock_table = client

    def mock_get_events(locality_id, table, status=None):
        raise ClientError(
            {
                "Error": {
                    "Code": "ServiceUnavailable",
                    "Message": "Mock DynamoDB failure",
                }
            },
            "Query",
        )

    monkeypatch.setattr(
        discom_router,
        "get_discom_events",
        mock_get_events,
    )

    response = test_client.get(
        "/discom/events",
        params={"locality_id": "kadiri-central"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Unable to retrieve DISCOM events."
    )


def test_list_discom_events_returns_empty_result(
    client,
    monkeypatch,
):
    test_client, mock_table = client

    monkeypatch.setattr(
        discom_router,
        "get_discom_events",
        lambda locality_id, table, status=None: [],
    )

    response = test_client.get(
        "/discom/events",
        params={"locality_id": "kadiri-central"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "locality_id": "kadiri-central",
        "count": 0,
        "events": [],
    }