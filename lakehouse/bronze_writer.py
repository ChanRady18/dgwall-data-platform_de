"""DE-106: Kafka -> Parquet (bronze layer)."""
import json
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from confluent_kafka import Consumer

# ---- settings ----
TOPICS = ["dgwall.wallet.transactions", "dgwall.wallet.wallets", "dgwall.fraud.alerts"]
LAKE = Path("lake/bronze")
BATCH_SIZE = 500          # write a file after this many rows...
FLUSH_SECONDS = 30        # ...or after this many seconds

buffers = defaultdict(list)       # table name -> rows waiting to be written


def to_row(event: dict, msg) -> dict:
    """Turn one Kafka message into one flat row. Bronze keeps everything as text."""
    if "op" in event:                         # a Debezium CDC event
        data = event["after"] or event["before"] or {}
        row = dict(data)
        row["_op"] = event["op"]
        row["_source_ts_ms"] = event["ts_ms"]
    else:                                     # a fraud alert
        row = dict(event)
        row["_op"] = None
        row["_source_ts_ms"] = None
    row["_kafka_topic"] = msg.topic()
    row["_kafka_offset"] = msg.offset()
    row["_ingested_at"] = datetime.now(timezone.utc).isoformat()
    return {k: (None if v is None else str(v)) for k, v in row.items()}


def write_parquet(table: str, rows: list[dict]) -> Path:
    """Write rows to lake/bronze/<table>/dt=YYYY-MM-DD/part-....parquet"""
    columns = sorted({k for r in rows for k in r})
    schema = pa.schema([(c, pa.string()) for c in columns])
    arrow_table = pa.Table.from_pylist(rows, schema=schema)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder = LAKE / table / f"dt={today}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"part-{int(time.time())}-{uuid.uuid4().hex[:6]}.parquet"
    pq.write_table(arrow_table, path)
    return path


consumer = Consumer({
    "bootstrap.servers": "localhost:29092",
    "group.id": "dgwall-bronze-writer",
    "auto.offset.reset": "earliest",      # first run: read ALL history, incl. the snapshot
    "enable.auto.commit": False,          # we commit ourselves, only AFTER the file is written
})
consumer.subscribe(TOPICS)


def flush():
    """Write every buffer to Parquet, then tell Kafka we're done with those messages."""
    written = 0
    for table, rows in buffers.items():
        if rows:
            path = write_parquet(table, rows)
            print(f"💾 {len(rows):>4} rows → {path}")
            written += len(rows)
    buffers.clear()
    if written:
        consumer.commit(asynchronous=False)   # safe point: data is on disk


print(f"🥉 Bronze writer started: {', '.join(TOPICS)} (Ctrl+C to stop)")
last_flush = time.time()

try:
    while True:
        msg = consumer.poll(1.0)
        if msg is not None and not msg.error() and msg.value() is not None:
            event = json.loads(msg.value())

            # TODO 1: get the table name from the topic name
            #   "dgwall.wallet.transactions" → "transactions"
            #   hint: msg.topic() gives the topic name; split it on "." and take the LAST part
            table = msg.topic().split(".")[-1]

            buffers[table].append(to_row(event, msg))

        total = sum(len(rows) for rows in buffers.values())

        # TODO 2: flush when EITHER total >= BATCH_SIZE
        #   OR (total > 0 AND more than FLUSH_SECONDS have passed since last_flush)
        #   hint: time.time() - last_flush  = seconds since the last flush
        if total >= BATCH_SIZE or (total > 0 and time.time() - last_flush >= FLUSH_SECONDS):
            flush()
            last_flush = time.time()

except KeyboardInterrupt:
    print("\nStopping... writing the last rows.")
finally:
    flush()
    consumer.close()