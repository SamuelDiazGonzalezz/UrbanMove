import io
import json
from unittest.mock import MagicMock

import pyarrow.parquet as pq
from conftest import load_lambda


def _valid_envelope(event_id="evt-1", event_type="TripRecorded", producer="rides"):
    return {
        "eventId": event_id,
        "eventType": event_type,
        "eventVersion": 1,
        "schema": "https://urbanmove.local/schemas/TripRecorded.v1.json",
        "occurredAt": "2026-12-24T12:00:00Z",
        "source": "vehicle-1",
        "producer": producer,
        "correlationId": "corr-1",
        "payload": {"vehicleId": "v-1", "destination": {"zoneId": "las-canteras"}},
    }


def test_valid_event_writes_raw_json_and_trusted_parquet():
    mod = load_lambda("analytics_ingest")
    mod.s3 = MagicMock()

    mod.handler({"Records": [{"body": json.dumps({"detail": _valid_envelope()})}]}, None)

    calls = mod.s3.put_object.call_args_list
    assert len(calls) == 2

    raw_call, trusted_call = calls[0].kwargs, calls[1].kwargs
    assert raw_call["Key"].startswith("raw/source=rides/event_type=TripRecorded/")
    assert raw_call["Key"].endswith(".json")
    assert raw_call["ContentType"] == "application/json"

    assert trusted_call["Key"].startswith("trusted/event_type=TripRecorded/year=2026/month=12/day=24/")
    assert trusted_call["Key"].endswith("/evt-1.parquet")
    assert trusted_call["ContentType"] == "application/vnd.apache.parquet"

    table = pq.read_table(io.BytesIO(trusted_call["Body"]))
    assert table.num_rows == 1
    assert table.column_names == [
        "event_id",
        "event_type",
        "event_version",
        "occurred_at",
        "producer",
        "correlation_id",
        "user_id",
        "vehicle_id",
        "zone_id",
        "payload_json",
    ]
    row = table.to_pylist()[0]
    assert row["event_id"] == "evt-1"
    assert row["event_type"] == "TripRecorded"
    assert row["event_version"] == 1
    assert row["zone_id"] == "las-canteras"
    assert json.loads(row["payload_json"])["vehicleId"] == "v-1"


def test_invalid_event_goes_to_quarantine_json_only():
    mod = load_lambda("analytics_ingest")
    mod.s3 = MagicMock()

    incomplete = {"eventId": "evt-bad", "eventType": "Broken"}
    mod.handler({"Records": [{"body": json.dumps({"detail": incomplete})}]}, None)

    calls = mod.s3.put_object.call_args_list
    assert len(calls) == 2
    assert calls[0].kwargs["Key"].startswith("raw/")
    assert calls[1].kwargs["Key"].startswith("quarantine/event_type=Broken/")
    assert calls[1].kwargs["Key"].endswith(".json")
    assert "faltan campos" in json.loads(calls[1].kwargs["Body"].decode("utf-8"))["reason"]


def test_zone_of_handles_multiple_payload_shapes():
    mod = load_lambda("analytics_ingest")
    assert mod.zone_of({"zoneId": "vegueta"}) == "vegueta"
    assert mod.zone_of({"destination": {"zoneId": "triana"}}) == "triana"
    assert mod.zone_of({"toZoneId": "la-isleta"}) == "la-isleta"
    assert mod.zone_of({}) is None
