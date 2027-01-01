import io
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pyarrow.parquet as pq
from conftest import load_lambda


def test_mart_builder_ignores_empty_records():
    mod = load_lambda("mart_builder")
    fake_con = MagicMock()
    fake_con.run.return_value = [[0]]
    fake_con.columns = [{"name": "build_id"}]
    mod.EVENTS = MagicMock()
    mod.S3 = MagicMock()
    with patch.object(mod, "connect", return_value=fake_con):
        res = mod.handler({"Records": []}, None)

    assert res == {"statusCode": 200}
    assert mod.S3.put_object.call_count == len(mod.MART_NAMES)
    fake_con.close.assert_called_once()


def test_mart_builder_inserts_fact_event_and_exports_curated_parquet():
    mod = load_lambda("mart_builder")
    fake_con = MagicMock()
    fake_con.run.return_value = [[1]]
    fake_con.columns = [{"name": "count"}]
    mod.EVENTS = MagicMock()
    mod.S3 = MagicMock()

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
    calls = mod.S3.put_object.call_args_list
    assert len(calls) == len(mod.MART_NAMES)
    for call in calls:
        assert call.kwargs["Key"].startswith("curated/mart=")
        assert call.kwargs["Key"].endswith("/snapshot.parquet")
        assert call.kwargs["ContentType"] == "application/vnd.apache.parquet"
        table = pq.read_table(io.BytesIO(call.kwargs["Body"]))
        assert table.num_rows == 1
    fake_con.close.assert_called_once()


def test_rows_to_parquet_bytes_normalizes_pg_types_and_empty_tables():
    mod = load_lambda("mart_builder")
    bid = uuid4()
    cols = [{"name": "build_id"}, {"name": "date_key"}, {"name": "occurred_at"}, {"name": "revenue"}]
    body = mod.rows_to_parquet_bytes(
        cols,
        [[bid, date(2026, 12, 24), datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc), Decimal("12.50")]],
    )
    table = pq.read_table(io.BytesIO(body))
    row = table.to_pylist()[0]
    assert row["build_id"] == str(bid)
    assert row["date_key"] == "2026-12-24"
    assert row["revenue"] == 12.5

    empty_body = mod.rows_to_parquet_bytes(cols, [])
    empty_table = pq.read_table(io.BytesIO(empty_body))
    assert empty_table.num_rows == 0
    assert empty_table.column_names == ["build_id", "date_key", "occurred_at", "revenue"]
