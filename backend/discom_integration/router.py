import os
from typing import Annotated, Literal

import boto3
from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.discom_integration.repository import (
    get_discom_events,
    save_discom_event,
)
from backend.discom_integration.schemas import DiscomEvent
from backend.security.discom_auth import verify_discom_api_key

router = APIRouter(
    prefix="/discom",
    tags=["DISCOM"],
)

DISCOM_EVENTS_TABLE = os.getenv(
    "DISCOM_EVENTS_TABLE",
    "BijliRadarDiscomEvents",
)

AWS_REGION = os.getenv(
    "AWS_DEFAULT_REGION",
    "ap-south-1",
)

EventStatus = Literal[
    "scheduled",
    "ongoing",
    "restored",
    "cancelled",
]


def get_discom_table():
    """Create the DISCOM DynamoDB table reference when requested."""

    dynamodb = boto3.resource(
        "dynamodb",
        region_name=AWS_REGION,
    )

    return dynamodb.Table(DISCOM_EVENTS_TABLE)


@router.get("/events")
def list_discom_events(
    locality_id: Annotated[
        str,
        Query(min_length=2, max_length=50),
    ],
    table=Depends(get_discom_table),
    status: EventStatus | None = None,
):
    """Retrieve DISCOM events for a locality."""

    try:
        events = get_discom_events(
            locality_id=locality_id,
            table=table,
            status=status,
        )

    except ClientError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve DISCOM events.",
        ) from exc

    return {
        "locality_id": locality_id,
        "count": len(events),
        "events": events,
    }


@router.post("/events")
def ingest_discom_event(
    event: DiscomEvent,
    _: None = Depends(verify_discom_api_key),
    table=Depends(get_discom_table),
):
    """Ingest a validated event from an authorized source."""

    try:
        result = save_discom_event(
            event=event,
            table=table,
        )

    except ClientError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to save DISCOM event.",
        ) from exc

    return result