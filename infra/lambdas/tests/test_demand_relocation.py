import json
from unittest.mock import MagicMock, patch

from conftest import load_lambda


def test_demand_relocation_publishes_only_for_non_cooling_deficit():
    mod = load_lambda("demand_relocation")

    fake_con = MagicMock()
    # Primera consulta: 2 zonas en DEFICIT y 1 en OK.
    # Segunda (cooldown vegueta): count=0 (publica).
    # Tercera (cooldown triana): count=1 (no publica, está en enfriamiento).
    # Cuarta (exceso): devuelve las-canteras con exceso.
    fake_con.columns = [{"name": "zone_id"}, {"name": "status"}, {"name": "available"}, {"name": "events_last_hour"}]

    def fake_rows(_con, sql, **_params):
        if "mart_demanda_current" in sql:
            return [
                {
                    "zone_id": "vegueta",
                    "zone_name": "Vegueta",
                    "status": "DEFICIT",
                    "available_now": 1,
                    "demand_last_hour": 6,
                    "deficit_reason": "low",
                },
                {
                    "zone_id": "triana",
                    "zone_name": "Triana",
                    "status": "DEFICIT",
                    "available_now": 0,
                    "demand_last_hour": 8,
                    "deficit_reason": "low",
                },
                {
                    "zone_id": "las-canteras",
                    "zone_name": "Las Canteras",
                    "status": "EXCESS",
                    "available_now": 9,
                    "demand_last_hour": 1,
                },
            ]
        return [{"zone_id": "las-canteras", "available_now": 9}]

    fake_con.run.side_effect = [
        [[0]],  # vegueta no en cooldown
        None,   # INSERT demand_signal
        [[1]],  # triana sí en cooldown
    ]

    event = {"Records": [{"body": json.dumps({"detail": {"correlationId": "corr-dem-1"}})}]}
    with (
        patch.object(mod, "connect", return_value=fake_con),
        patch.object(mod, "rows", side_effect=fake_rows),
        patch.object(mod, "publish") as mock_publish,
    ):
        res = mod.handler(event, None)

    assert res == {"statusCode": 200}
    assert mock_publish.call_count == 1
    payload, corr = mock_publish.call_args.args
    assert payload["zoneId"] == "vegueta"
    assert corr == "corr-dem-1"
    fake_con.close.assert_called_once()


def test_demand_relocation_publish_sends_eventbridge_envelope():
    mod = load_lambda("demand_relocation")
    mod.EVENTS = MagicMock()

    mod.publish({"zoneId": "vegueta", "fromZoneId": "las-canteras"}, "corr-99")

    mod.EVENTS.put_events.assert_called_once()
    entry = mod.EVENTS.put_events.call_args.kwargs["Entries"][0]
    assert entry["DetailType"] == "DemandHotspotDetected"
    assert entry["Source"] == "urbanmove.demand-relocation"
    detail = json.loads(entry["Detail"])
    assert detail["correlationId"] == "corr-99"
