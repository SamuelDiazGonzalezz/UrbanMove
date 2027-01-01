import json
from unittest.mock import patch

from conftest import load_lambda


def _sqs(event_type, payload, event_id="evt-1", corr="corr-1"):
    return {
        "Records": [
            {
                "body": json.dumps(
                    {
                        "detail": {
                            "eventId": event_id,
                            "eventType": event_type,
                            "correlationId": corr,
                            "payload": payload,
                        }
                    }
                )
            }
        ]
    }


def test_battery_low_opens_charge_order():
    mod = load_lambda("maintenance_detection")
    with patch.object(mod, "post", return_value={"result": "CREATED"}) as mock_post:
        res = mod.handler(_sqs("VehicleBatteryLow", {"vehicleId": "v-1", "batteryPct": 12}), None)

    assert res == {"statusCode": 200}
    mock_post.assert_called_once()
    path, body, corr = mock_post.call_args.args
    assert path == "/internal/maintenance-orders"
    assert body["type"] == "CHARGE"
    assert corr == "corr-1"


def test_incident_reported_maps_type_correctly():
    mod = load_lambda("maintenance_detection")
    with patch.object(mod, "post", return_value={"result": "CREATED"}) as mock_post:
        mod.handler(_sqs("IncidentReported", {"vehicleId": "v-2", "type": "BRAKE", "description": "Freno roto"}), None)
        mod.handler(_sqs("IncidentReported", {"vehicleId": "v-3", "type": "BATTERY", "description": "No carga"}), None)

    assert mock_post.call_args_list[0].args[1]["type"] == "REPAIR"
    assert mock_post.call_args_list[1].args[1]["type"] == "CHARGE"


def test_trip_recorded_registers_usage():
    mod = load_lambda("maintenance_detection")
    with patch.object(mod, "post", return_value={"result": "OK"}) as mock_post:
        mod.handler(_sqs("TripRecorded", {"vehicleId": "v-9"}), None)

    assert mock_post.call_args.args[0] == "/internal/vehicles/v-9/usage"


def test_unknown_event_is_ignored():
    mod = load_lambda("maintenance_detection")
    with patch.object(mod, "post") as mock_post:
        mod.handler(_sqs("SomethingElse", {"vehicleId": "v-1"}), None)

    mock_post.assert_not_called()
