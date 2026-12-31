import json
from unittest.mock import MagicMock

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


def test_valid_event_writes_raw_and_trusted():
    mod = load_lambda("analytics_ingest")
    mod.s3 = MagicMock()

    mod.handler({"Records": [{"body": json.dumps({"detail": _valid_envelope()})}]}, None)

    keys = [call.kwargs["Key"] for call in mod.s3.put_object.call_args_list]
    assert len(keys) == 2
    assert keys[0].startswith("raw/source=rides/event_type=TripRecorded/")
    assert keys[1].startswith("trusted/event_type=TripRecorded/")


def test_invalid_event_goes_to_quarantine():
    mod = load_lambda("analytics_ingest")
    mod.s3 = MagicMock()

    incomplete = {"eventId": "evt-bad", "eventType": "Broken"}
    mod.handler({"Records": [{"body": json.dumps({"detail": incomplete})}]}, None)

    keys = [call.kwargs["Key"] for call in mod.s3.put_object.call_args_list]
    assert len(keys) == 2
    assert keys[0].startswith("raw/")
    assert keys[1].startswith("quarantine/event_type=Broken/")


def test_zone_of_handles_multiple_payload_shapes():
    mod = load_lambda("analytics_ingest")
    assert mod.zone_of({"zoneId": "vegueta"}) == "vegueta"
    assert mod.zone_of({"destination": {"zoneId": "triana"}}) == "triana"
    assert mod.zone_of({"toZoneId": "la-isleta"}) == "la-isleta"
    assert mod.zone_of({}) is None
