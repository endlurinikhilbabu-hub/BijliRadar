from typing import Any, Mapping

from backend.discom_integration.schemas import DiscomEvent


def normalize_discom_event(
    raw_event: Mapping[str, Any],
) -> DiscomEvent:
    """
    Validate and convert a provider event into BijliRadar's
    normalized DISCOM event schema.
    Provider-specific field mapping will be added when an
    authorized provider data format is available.
    """
    return DiscomEvent.model_validate(raw_event)