import json
from decimal import Decimal
from collections import defaultdict, deque
from datetime import datetime, timedelta
from confluent_kafka import Consumer

# ---- fraud rule settings ----
LARGE_PAYMENT_LIMIT = Decimal("40.00")
VELOCITY_MAX = 8                          # more than 8 payments...
VELOCITY_WINDOW = timedelta(seconds=30)   # ...within 30 seconds

# one "notebook" (list of payment times) per wallet
recent_payments = defaultdict(deque)

consumer = Consumer({
    "bootstrap.servers": "localhost:29092",
    "group.id": "dgwall-fraud-detector",
    "auto.offset.reset": "latest",
})
consumer.subscribe(["dgwall.wallet.transactions"])

print("🕵️ Fraud detector started. Waiting for transactions... (Ctrl+C to stop)")

try:
    while True:
        msg = consumer.poll(1.0)
        if msg is None:
            continue
        if msg.error():
            print("⚠️ Kafka error:", msg.error())
            continue
        if msg.value() is None:
            continue

        event = json.loads(msg.value())

        # only NEW rows (inserts)
        if event["op"] != "c":
            continue

        txn = event["after"]
        print(f"📥 {txn['txn_type']} | {txn['status']} | {txn['amount']} | from wallet {txn['from_wallet_id']}")

        # only payments (top-ups come from the bank, not users)
        if txn["txn_type"] != "payment":
            continue

        # ---- RULE 1: large payment ----
        amount = Decimal(txn["amount"])
        if amount > LARGE_PAYMENT_LIMIT:
            print(f"🚨 LARGE PAYMENT: {amount} {txn['currency_code']} "
                  f"from wallet {txn['from_wallet_id']} (limit {LARGE_PAYMENT_LIMIT})")

        # ---- RULE 2: velocity ----
        wallet_id = txn["from_wallet_id"]
        event_time = datetime.fromisoformat(txn["created_at"])

        times = recent_payments[wallet_id]     # open this wallet's notebook
        times.append(event_time)               # 1) write the new time

        # 2) cross out times older than 30 seconds
        while times and times[0] < event_time - VELOCITY_WINDOW:
            times.popleft()

        # 3) count what's left
        if len(times) > VELOCITY_MAX:
            print(f"🚨 VELOCITY: wallet {wallet_id} made {len(times)} payments in {VELOCITY_WINDOW.seconds}s")

except KeyboardInterrupt:
    print("\nFraud detector stopped.")
finally:
    consumer.close()