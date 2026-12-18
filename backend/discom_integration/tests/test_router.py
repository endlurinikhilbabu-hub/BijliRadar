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


def test_ingest_discom_event_rejects_missing_api_key(
    client,
    monkeypatch,
):
    test_client, _ = client
    monkeypatch.delenv("DISCOM_INGESTION_API_KEY", raising=False)

    response = test_client.post(
        "/discom/events",
        json={},
    )

    assert response.status_code == 401


def test_ingest_discom_event_rejects_invalid_api_key(
    client,
    monkeypatch,
):
    test_client, _ = client
    monkeypatch.setenv("DISCOM_INGESTION_API_KEY", "test-secret")

    response = test_client.post(
        "/discom/events",
        headers={"X-API-Key": "wrong-secret"},
        json={},
    )

    assert response.status_code == 401


def test_ingest_discom_event_creates_event(
    client,
    monkeypatch,
):
    test_client, mock_table = client
    monkeypatch.setenv("DISCOM_INGESTION_API_KEY", "test-secret")

    expected_result = {
        "action": "created",
        "event": {"event_id": "test-event-1"},
    }

    def mock_save_event(event, table):
        assert event.provider == "APSPDCL"
        assert table is mock_table
        return expected_result

    monkeypatch.setattr(
        discom_router,
        "save_discom_event",
        mock_save_event,
    )

    payload = {
        "provider": "APSPDCL",
        "provider_event_id": "DEMO-001",
        "locality_id": "kadiri-central",
        "affected_grid_cells": ["A1", "A2"],
        "event_type": "power_outage",
        "status": "scheduled",
        "scheduled_start": "2026-12-20T10:00:00+05:30",
        "scheduled_end": "2026-12-20T12:00:00+05:30",
        "description": "Synthetic test event",
        "source_url": None,
    }

    response = test_client.post(
        "/discom/events",
        headers={"X-API-Key": "test-secret"},
        json=payload,
    )

    assert response.status_code == 200
    assert response.json() == expected_result


def test_ingest_discom_event_rejects_invalid_payload(
    client,
    monkeypatch,
):
    test_client, _ = client
    monkeypatch.setenv("DISCOM_INGESTION_API_KEY", "test-secret")

    response = test_client.post(
        "/discom/events",
        headers={"X-API-Key": "test-secret"},
        json={},
    )

    assert response.status_code == 422


def test_ingest_discom_event_handles_dynamodb_error(
    client,
    monkeypatch,
):
    test_client, _ = client
    monkeypatch.setenv("DISCOM_INGESTION_API_KEY", "test-secret")

    def mock_save_event(event, table):
        raise ClientError(
            {
                "Error": {
                    "Code": "ServiceUnavailable",
                    "Message": "Mock DynamoDB failure",
                }
            },
            "PutItem",
        )

    monkeypatch.setattr(
        discom_router,
        "save_discom_event",
        mock_save_event,
    )

    payload = {
        "provider": "APSPDCL",
        "provider_event_id": "DEMO-002",
        "locality_id": "kadiri-central",
        "affected_grid_cells": ["A1"],
        "event_type": "power_outage",
        "status": "scheduled",
        "scheduled_start": "2026-12-20T10:00:00+05:30",
        "scheduled_end": "2026-12-20T12:00:00+05:30",
    }

    response = test_client.post(
        "/discom/events",
        headers={"X-API-Key": "test-secret"},
        json=payload,
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Unable to save DISCOM event."
    )