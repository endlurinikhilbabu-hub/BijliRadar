import pytest
from pydantic import ValidationError

from backend.discom_integration.provider_mapper import map_provider_payload


def test_maps_provider_a_format():
    raw = {
        "eventId": "EVT-1001",
        "area": "kadiri-central",
        "cells": ["a3", "b2"],
        "eventType": "power_outage",
        "status": "ongoing",
        "startTime": "2026-12-18T18:00:00+05:30",
        "endTime": "2026-12-18T20:00:00+05:30",
    }
    fields = {
        "provider_event_id": "eventId",
        "locality_id": "area",
        "affected_grid_cells": "cells",
        "event_type": "eventType",
        "status": "status",
        "scheduled_start": "startTime",
        "scheduled_end": "endTime",
    }

    event = map_provider_payload(
        raw, provider="ProviderA", field_map=fields
    )

    assert event.provider_event_id == "EVT-1001"
    assert event.affected_grid_cells == ["A3", "B2"]


def test_maps_provider_b_format():
    raw = {
        "outage_reference": "EVT-2001",
        "locality": "kadiri-central",
        "affected_zones": ["c1", "c2"],
        "category": "power_outage",
        "state": "scheduled",
        "start_time": "2026-12-18T21:00:00+05:30",
        "end_time": "2026-12-18T23:00:00+05:30",
    }
    fields = {
        "provider_event_id": "outage_reference",
        "locality_id": "locality",
        "affected_grid_cells": "affected_zones",
        "event_type": "category",
        "status": "state",
        "scheduled_start": "start_time",
        "scheduled_end": "end_time",
    }

    event = map_provider_payload(
        raw, provider="ProviderB", field_map=fields
    )

    assert event.provider_event_id == "EVT-2001"
    assert event.affected_grid_cells == ["C1", "C2"]


def test_rejects_missing_required_fields():
    raw = {
        "eventId": "EVT-3001",
        "area": "kadiri-central",
    }

    fields = {
        "provider_event_id": "eventId",
        "locality_id": "area",
    }

    with pytest.raises(ValidationError):
        map_provider_payload(
            raw,
            provider="ProviderA",
            field_map=fields,
        )


def test_rejects_invalid_provider_timestamp():
    raw = {
        "eventId": "EVT-4001",
        "area": "kadiri-central",
        "cells": ["A3"],
        "eventType": "power_outage",
        "status": "ongoing",
        "startTime": "2026-12-18T18:00:00",
        "endTime": "2026-12-18T20:00:00+05:30",
    }

    fields = {
        "provider_event_id": "eventId",
        "locality_id": "area",
        "affected_grid_cells": "cells",
        "event_type": "eventType",
        "status": "status",
        "scheduled_start": "startTime",
        "scheduled_end": "endTime",
    }

    with pytest.raises(ValidationError):
        map_provider_payload(
            raw,
            provider="ProviderA",
            field_map=fields,
        )


def test_rejects_provider_field_override():
    with pytest.raises(
        ValueError,
        match="Provider identity must be supplied separately",
    ):
        map_provider_payload(
            {},
            provider="ProviderA",
            field_map={"provider": "source"},
        )


def test_rejects_unknown_normalized_field():
    with pytest.raises(
        ValueError,
        match="Unsupported normalized field: localty_id",
    ):
        map_provider_payload(
            {},
            provider="ProviderA",
            field_map={"localty_id": "area"},
        )
