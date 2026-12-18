import os
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from typing import Literal

import boto3
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.query_reports.aggregation import aggregate_reports

router = APIRouter(prefix="/reports", tags=["Reports"])

TABLE_NAME = os.getenv("DYNAMODB_TABLE", "BijliRadarReports")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "ap-south-1")
COOLDOWN_MINUTES = 5

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
reports_table = dynamodb.Table(TABLE_NAME)


class ReportCreate(BaseModel):
    locality_id: str = Field(min_length=2, max_length=50)
    grid_cell: str = Field(min_length=2, max_length=10)
    issue_type: Literal["power_outage", "voltage_fluctuation"]
    description: str | None = Field(default=None, max_length=300)


def has_active_cooldown_lock(locality_id: str, grid_cell: str) -> bool:
    """Check whether a grid cell has an unexpired cooldown lock."""

    response = reports_table.get_item(
        Key={
            "locality_id": locality_id,
            "report_key": f"!COOLDOWN#{grid_cell}",
        },
        ConsistentRead=True,
    )

    lock = response.get("Item")

    if not lock:
        return False

    return lock.get("expires_at", 0) > int(
        datetime.now(timezone.utc).timestamp()
    )


@router.post("", status_code=201)
def create_report(report: ReportCreate):
    now = datetime.now(timezone.utc)
    reported_at = now.isoformat()
    report_id = str(uuid4())

    now_epoch = int(now.timestamp())
    expires_at = now_epoch + (COOLDOWN_MINUTES * 60)

    new_report = {
        "locality_id": report.locality_id,
        "report_key": f"{reported_at}#{report_id}",
        "report_id": report_id,
        "grid_cell": report.grid_cell,
        "issue_type": report.issue_type,
        "description": report.description or "",
        "status": "accepted",
        "reported_at": reported_at,
    }

    cooldown_lock = {
        "locality_id": report.locality_id,
        "report_key": f"!COOLDOWN#{report.grid_cell}",
        "record_type": "cooldown_lock",
        "grid_cell": report.grid_cell,
        "expires_at": expires_at,
    }

    try:
        reports_table.meta.client.transact_write_items(
            TransactItems=[
                {
                    "Put": {
                        "TableName": TABLE_NAME,
                        "Item": new_report,
                        "ConditionExpression": (
                            "attribute_not_exists(locality_id) "
                            "AND attribute_not_exists(report_key)"
                        ),
                    }
                },
                {
                    "Put": {
                        "TableName": TABLE_NAME,
                        "Item": cooldown_lock,
                        "ConditionExpression": (
                            "attribute_not_exists(locality_id) "
                            "OR #expiry <= :now"
                        ),
                        "ExpressionAttributeNames": {
                            "#expiry": "expires_at",
                        },
                        "ExpressionAttributeValues": {
                            ":now": now_epoch,
                        },
                    }
                },
            ]
        )

    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "")

        if error_code == "TransactionCanceledException":
            try:
                duplicate = has_active_cooldown_lock(
                    report.locality_id,
                    report.grid_cell,
                )
            except ClientError as lookup_exc:
                raise HTTPException(
                    status_code=503,
                    detail="Unable to process outage report.",
                ) from lookup_exc

            if duplicate:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"An outage report for grid cell {report.grid_cell} "
                        f"already exists in this locality. Please wait "
                        f"{COOLDOWN_MINUTES} minutes before reporting again."
                    ),
                ) from exc

        raise HTTPException(
            status_code=503,
            detail="Unable to process outage report."
        ) from exc

    return {
        "success": True,
        "message": "Outage report saved successfully.",
        "report": new_report,
    }


@router.get("")
def get_reports(
    locality_id: str = Query(min_length=2, max_length=50)
):
    try:
        response = reports_table.query(
            KeyConditionExpression=Key("locality_id").eq(locality_id),
            ScanIndexForward=False,
        )
        items = response.get("Items", [])

        while response.get("LastEvaluatedKey"):
            response = reports_table.query(
                KeyConditionExpression=Key("locality_id").eq(locality_id),
                ScanIndexForward=False,
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response.get("Items", []))
    except ClientError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve outage reports.",
        ) from exc

    reports = [
        item
        for item in items
        if item.get("record_type") != "cooldown_lock"
    ]

    return {
        "locality_id": locality_id,
        "count": len(reports),
        "reports": reports,
    }


@router.get("/summary")
def get_grid_summary(
    locality_id: str = Query(min_length=2, max_length=50)
):
    window_minutes = 120
    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(minutes=window_minutes)
    ).isoformat()

    try:
        response = reports_table.query(
            KeyConditionExpression=(
                Key("locality_id").eq(locality_id)
                & Key("report_key").gte(cutoff)
            ),
            ScanIndexForward=False,
        )
        reports = response.get("Items", [])

        while response.get("LastEvaluatedKey"):
            response = reports_table.query(
                KeyConditionExpression=(
                    Key("locality_id").eq(locality_id)
                    & Key("report_key").gte(cutoff)
                ),
                ScanIndexForward=False,
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            reports.extend(response.get("Items", []))
    except ClientError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve grid summary.",
        ) from exc

    summary = aggregate_reports(
        reports,
        window_minutes=window_minutes,
    )
    grid_cells = [
        {
            **cell,
            "status": (
                "danger"
                if cell["risk_level"] in ("critical", "high")
                else "warning"
                if cell["risk_level"] == "moderate"
                else "normal"
            ),
        }
        for cell in summary["grid_cells"]
    ]

    return {
        "locality_id": locality_id,
        "window_hours": window_minutes // 60,
        "total_reports": summary["total_reports"],
        "affected_cells": summary["affected_cells"],
        "grid_cells": grid_cells,
    }
