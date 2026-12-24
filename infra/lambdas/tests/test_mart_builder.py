import json
from unittest.mock import MagicMock, patch

from conftest import load_lambda


def test_mart_builder_ignores_empty_records():
    mod = load_lambda("mart_builder")
    fake_con = MagicMock()
    fake_con.run.return_value = [[0]]
    mod.EVENTS = MagicMock()
    with patch.object(mod, "connect", return_value=fake_con):
        res = mod.handler({"Records": []}, None)

    assert res == {"statusCode": 200}
    fake_con.close.assert_called_once()


def test_mart_builder_inserts_fact_event_and_builds_marts():
    mod = load_lambda("mart_builder")
    fake_con = MagicMock()
    fake_con.run.return_value = [[1]]
    mod.EVENTS = MagicMock()

    envelope = {
        "eventId": "evt-100",
        "eventType": "TripRecorded",
        "eventVersion": 1,
        "occurredAt": "2026-12-24T12:00:00Z",
        "producer": "rides",
        "correlationId": "corr-mb-1",
        "payload": {"vehicleId": "v-1", "destination": {"zoneId": "triana"}},
    }
    event = {"Records": [{"body": json.dumps({"detail": envelope})}]}

    with patch.object(mod, "connect", return_value=fake_con):
        res = mod.handler(event, None)

    assert res == {"statusCode": 200}
    assert fake_con.run.call_count >= 1
    fake_con.close.assert_called_once()
