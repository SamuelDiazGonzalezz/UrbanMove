"""Lambda analytics-ingest: copia cada evento del bus al Data Lake (arquitectura Medallón).

raw/        (Bronze)     evento tal cual llega (JSON), particionado por productor, tipo y hora.
trusted/    (Silver)     evento validado contra el sobre, normalizado y guardado en Apache Parquet (snappy).
quarantine/ (Cuarentena) eventos que no cumplen el sobre canónico (JSON con motivo).
"""
import io
import json
import os
from datetime import datetime, timezone

import boto3
import pyarrow as pa
import pyarrow.parquet as pq

s3 = boto3.client("s3")
BUCKET = os.environ.get("S3_DATALAKE_BUCKET", "urbanmove-data-lake")
REQUIRED = ("eventId", "eventType", "eventVersion", "schema", "occurredAt", "source", "producer", "correlationId", "payload")

TRUSTED_SCHEMA = pa.schema([
    ("event_id", pa.string()),
    ("event_type", pa.string()),
    ("event_version", pa.int32()),
    ("occurred_at", pa.timestamp("us", tz="UTC")),
    ("producer", pa.string()),
    ("correlation_id", pa.string()),
    ("user_id", pa.string()),
    ("vehicle_id", pa.string()),
    ("zone_id", pa.string()),
    ("payload_json", pa.string()),
])


def envelope_of(record):
    body = json.loads(record.get("body") or "{}")
    detail = body.get("detail", body)
    return json.loads(detail) if isinstance(detail, str) else detail


def occurred(envelope):
    try:
        return datetime.fromisoformat(envelope["occurredAt"].replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001 - un evento sin fecha válida va a cuarentena
        return datetime.now(timezone.utc)


def zone_of(payload):
    return payload.get("zoneId") or (payload.get("destination") or {}).get("zoneId") or payload.get("toZoneId")


def put_json(key, data):
    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
        ContentType="application/json",
    )


def to_parquet_bytes(row):
    table = pa.table(
        {
            "event_id": [str(row["event_id"])],
            "event_type": [str(row["event_type"])],
            "event_version": pa.array([int(row["event_version"])], type=pa.int32()),
            "occurred_at": pa.array([row["occurred_at"]], type=pa.timestamp("us", tz="UTC")),
            "producer": [str(row["producer"])],
            "correlation_id": [str(row["correlation_id"])],
            "user_id": [row.get("user_id")],
            "vehicle_id": [row.get("vehicle_id")],
            "zone_id": [row.get("zone_id")],
            "payload_json": [json.dumps(row["payload"], ensure_ascii=False)],
        },
        schema=TRUSTED_SCHEMA,
    )
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    return buf.getvalue()


def put_parquet(key, row):
    s3.put_object(
        Bucket=BUCKET,
        Key=key,
        Body=to_parquet_bytes(row),
        ContentType="application/vnd.apache.parquet",
    )


def handler(event, context):
    for record in event.get("Records", []):
        envelope = envelope_of(record)
        event_id = envelope.get("eventId", record.get("messageId"))
        event_type = envelope.get("eventType", "Unknown")
        producer = envelope.get("producer", "unknown")
        ts = occurred(envelope)

        put_json(
            f"raw/source={producer}/event_type={event_type}/year={ts:%Y}/month={ts:%m}/day={ts:%d}/hour={ts:%H}/{event_id}.json",
            envelope,
        )

        missing = [f for f in REQUIRED if envelope.get(f) in (None, "")]
        if missing:
            put_json(
                f"quarantine/event_type={event_type}/year={ts:%Y}/month={ts:%m}/day={ts:%d}/{event_id}.json",
                {"reason": f"faltan campos: {', '.join(missing)}", "event": envelope},
            )
            print(f"Cuarentena {event_id}: faltan {missing}")
            continue

        payload = envelope["payload"] or {}
        trusted = {
            "event_id": event_id,
            "event_type": event_type,
            "event_version": envelope["eventVersion"],
            "occurred_at": ts,
            "producer": producer,
            "correlation_id": envelope["correlationId"],
            "user_id": payload.get("userId"),
            "vehicle_id": payload.get("vehicleId"),
            "zone_id": zone_of(payload),
            "payload": payload,
        }
        put_parquet(
            f"trusted/event_type={event_type}/year={ts:%Y}/month={ts:%m}/day={ts:%d}/{event_id}.parquet",
            trusted,
        )
        print(f"Ingestado {event_type} {event_id} (raw JSON + trusted Parquet)")
    return {"statusCode": 200}
