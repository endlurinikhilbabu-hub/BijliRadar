from unittest.mock import MagicMock

from backend.discom_integration.repository import get_discom_events


def test_get_events_returns_all_pages_for_locality():
    table = MagicMock()
    table.query.side_effect = [
        {
            "Items": [
                {
                    "locality_id": "kadiri-central",
                    "event_id": "event-1",
                    "status": "scheduled",
                }
            ],
            "LastEvaluatedKey": {
                "locality_id": "kadiri-central",
                "event_id": "event-1",
            },
        },
        {
            "Items": [
                {
                    "locality_id": "kadiri-central",
                    "event_id": "event-2",
                    "status": "ongoing",
                }
            ]
        },
    ]

    result = get_discom_events(
        locality_id="kadiri-central",
        table=table,
    )

    assert len(result) == 2
    assert result[0]["event_id"] == "event-1"
    assert result[1]["event_id"] == "event-2"
    assert table.query.call_count == 2


def test_get_events_filters_by_status():
    table = MagicMock()
    table.query.return_value = {
        "Items": [
            {
                "locality_id": "kadiri-central",
                "event_id": "event-1",
                "status": "scheduled",
            },
            {
                "locality_id": "kadiri-central",
                "event_id": "event-2",
                "status": "ongoing",
            },
        ]
    }

    result = get_discom_events(
        locality_id="kadiri-central",
        table=table,
        status="ongoing",
    )

    assert len(result) == 1
    assert result[0]["event_id"] == "event-2"


def test_get_events_returns_empty_list_when_no_events_exist():
    table = MagicMock()
    table.query.return_value = {"Items": []}

    result = get_discom_events(
        locality_id="kadiri-central",
        table=table,
    )

    assert result == []


def test_get_events_excludes_items_from_other_localities():
    table = MagicMock()
    table.query.return_value = {
        "Items": [
            {
                "locality_id": "kadiri-central",
                "event_id": "event-1",
                "status": "ongoing",
            },
            {
                "locality_id": "another-locality",
                "event_id": "event-2",
                "status": "ongoing",
            },
        ]
    }

    result = get_discom_events(
        locality_id="kadiri-central",
        table=table,
    )

    assert len(result) == 1
    assert all(
        event["locality_id"] == "kadiri-central"
        for event in result
    )