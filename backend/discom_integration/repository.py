from datetime import datetime, timezone
from typing import Any

from botocore.exceptions import ClientError

from backend.discom_integration.identity import generate_event_id
from backend.discom_integration.schemas import DiscomEvent


def save_discom_event(
    event: DiscomEvent,
    table: Any,
) -> dict:
    """
    Insert a new DISCOM event or update an existing event.

    Expected DynamoDB keys:
        Partition key: locality_id
        Sort key: event_id
    """
    now = datetime.now(timezone.utc).isoformat()
    event_id = generate_event_id(event)

    event_data = event.model_dump(mode="json")

    item = {
        "locality_id": event.locality_id,
        "event_id": event_id,
        **event_data,
        "created_at": now,
        "updated_at": now,
    }

    try:
        table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(locality_id) "
                "AND attribute_not_exists(event_id)"
            ),
        )

        return {
            "action": "created",
            "event": item,
        }

    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")

        if error_code != "ConditionalCheckFailedException":
            raise

    update_fields = {
        "provider": event.provider,
        "provider_event_id": event.provider_event_id,
        "event_type": event.event_type,
        "status": event.status,
        "affected_grid_cells": event.affected_grid_cells,
        "scheduled_start": event.scheduled_start.isoformat(),
        "scheduled_end": event.scheduled_end.isoformat(),
        "description": event.description,
        "source_url": event.source_url,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    expression_names = {
        f"#{field}": field
        for field in update_fields
    }

    expression_values = {
        f":{field}": value
        for field, value in update_fields.items()
    }

    update_expression = (
        "SET "
        + ", ".join(
            f"#{field} = :{field}"
            for field in update_fields
        )
    )

    response = table.update_item(
        Key={
            "locality_id": event.locality_id,
            "event_id": event_id,
        },
        UpdateExpression=update_expression,
        ConditionExpression=(
            "attribute_exists(locality_id) "
            "AND attribute_exists(event_id)"
        ),
        ExpressionAttributeNames=expression_names,
        ExpressionAttributeValues=expression_values,
        ReturnValues="ALL_NEW",
    )

    return {
        "action": "updated",
        "event": response.get("Attributes", {}),
    }
