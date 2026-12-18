from backend.discom_integration.identity import generate_event_id
from backend.discom_integration.schemas import DiscomEvent


def create_event(
    provider: str = "ProviderA",
    provider_event_id: str = "EVT-1001",
) -> DiscomEvent:
    return DiscomEvent(
        provider=provider,
        provider_event_id=provider_event_id,
        locality_id="kadiri-central",
        affected_grid_cells=["A3", "B2"],
        event_type="power_outage",
        status="ongoing",
        scheduled_start="2026-12-18T18:00:00+05:30",
        scheduled_end="2026-12-18T20:00:00+05:30",
    )


def test_same_event_generates_same_id():
    event = create_event()

    first_id = generate_event_id(event)
    second_id = generate_event_id(event)

    assert first_id == second_id


def test_different_providers_generate_different_ids():
    event_a = create_event(provider="ProviderA")
    event_b = create_event(provider="ProviderB")

    assert generate_event_id(event_a) != generate_event_id(event_b)


def test_different_provider_event_ids_generate_different_ids():
    event_a = create_event(provider_event_id="EVT-1001")
    event_b = create_event(provider_event_id="EVT-2001")

    assert generate_event_id(event_a) != generate_event_id(event_b)
