import os
from typing import Annotated, Literal

import boto3
from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.discom_integration.repository import get_discom_events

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