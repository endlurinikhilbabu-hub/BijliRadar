import pytest
from pydantic import ValidationError

from backend.discom_integration.adapter import normalize_discom_event


@pytest.fixture
def valid_event():
    return {
        "provider": "APSPDCL",
        "provider_event_id": "AP-OUT-1001",
        "locality_id": "kadiri-central",
        "affected_grid_cells": ["a3", "b2"],
        "event_type": "power_outage",
        "status": "ongoing",
        "scheduled_start": "2026-12-18T18:00:00+05:30",
        "scheduled_end": "2026-12-18T20:00:00+05:30",
        "description": "Test maintenance event",
        "source_url": None,
    }


def test_normalizes_valid_event(valid_event):
    event = normalize_discom_event(valid_event)

    assert event.provider == "APSPDCL"
    assert event.locality_id == "kadiri-central"
    assert event.affected_grid_cells == ["A3", "B2"]
    assert event.status == "ongoing"


def test_rejects_naive_timestamp(valid_event):
    valid_event["scheduled_start"] = "2026-12-18T18:00:00"

    with pytest.raises(ValidationError):
        normalize_discom_event(valid_event)


def test_rejects_duplicate_grid_cells(valid_event):
    valid_event["affected_grid_cells"] = ["A3", "a3"]

    with pytest.raises(ValidationError):
        normalize_discom_event(valid_event)


def test_rejects_unsupported_status(valid_event):
    valid_event["status"] = "unknown"

    with pytest.raises(ValidationError):
        normalize_discom_event(valid_event)


def test_rejects_end_before_start(valid_event):
    valid_event["scheduled_end"] = "2026-12-18T17:00:00+05:30"

    with pytest.raises(ValidationError):
        normalize_discom_event(valid_event)


def test_rejects_unexpected_fields(valid_event):
    valid_event["unknown_field"] = "unexpected"

    with pytest.raises(ValidationError):
        normalize_discom_event(valid_event)
