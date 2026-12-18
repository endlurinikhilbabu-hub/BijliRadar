from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class DiscomEvent(BaseModel):
    """Normalized outage event from an authorized DISCOM source."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    provider: str = Field(min_length=2, max_length=100)
    provider_event_id: str = Field(min_length=1, max_length=150)
    locality_id: str = Field(min_length=2, max_length=50)

    affected_grid_cells: list[str] = Field(
        min_length=1,
        max_length=100,
    )

    event_type: Literal[
        "power_outage",
        "voltage_issue",
        "scheduled_maintenance",
    ]

    status: Literal[
        "scheduled",
        "ongoing",
        "restored",
        "cancelled",
    ]

    scheduled_start: datetime
    scheduled_end: datetime

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    source_url: str | None = Field(
        default=None,
        max_length=2048,
    )

    @field_validator("affected_grid_cells")
    @classmethod
    def validate_grid_cells(cls, cells: list[str]) -> list[str]:
        normalized = [cell.strip().upper() for cell in cells]

        if any(not cell for cell in normalized):
            raise ValueError("Grid cell identifiers cannot be empty")

        if len(normalized) != len(set(normalized)):
            raise ValueError("Duplicate grid cells are not allowed")

        return normalized

    @field_validator("scheduled_start", "scheduled_end")
    @classmethod
    def validate_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Timestamps must include timezone information"
            )
        return value

    @model_validator(mode="after")
    def validate_event_period(self):
        if self.scheduled_end <= self.scheduled_start:
            raise ValueError(
                "Event end must be after event start"
            )
        return self