from typing import Any, Mapping

from backend.discom_integration.adapter import normalize_discom_event
from backend.discom_integration.schemas import DiscomEvent


def map_provider_payload(
    raw_event: Mapping[str, Any],
    *,
    provider: str,
    field_map: Mapping[str, str],
) -> DiscomEvent:
    """
    Map provider-specific fields into BijliRadar's
    normalized DISCOM event schema.
    """
    normalized_data: dict[str, Any] = {
        "provider": provider,
    }

    for normalized_field, provider_field in field_map.items():
        if normalized_field == "provider":
            raise ValueError(
                "Provider identity must be supplied separately"
            )
        if normalized_field not in DiscomEvent.model_fields:
            raise ValueError(
                f"Unsupported normalized field: {normalized_field}"
            )
        if provider_field in raw_event:
            normalized_data[normalized_field] = raw_event[provider_field]

    return normalize_discom_event(normalized_data)
