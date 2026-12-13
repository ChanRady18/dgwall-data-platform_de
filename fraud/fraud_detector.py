import json
from decimal import Decimal
from collections import defaultdict, deque
from datetime import datetime, timedelta
from confluent_kafka import Consumer, Producer

# ---- fraud rule settings ----
LARGE_PAYMENT_LIMIT = Decimal("40.00")
VELOCITY_MAX = 8
VELOCITY_WINDOW = timedelta(seconds=30)
FAILED_IN_A_ROW_MAX = 3

# ---- memory (state) per wallet ----
recent_payments = defaultdict(deque)   # Rule 2: recent payment times
failed_streak = defaultdict(int)       # Rule 3: failed payments in a row

consumer = Consumer({
    "bootstrap.servers": "localhost:29092",
    "group.id": "dgwall-fraud-detector",
    "auto.offset.reset": "latest",
})
consumer.subscribe(["dgwall.wallet.transactions"])

producer = Producer({"bootstrap.servers": "localhost:29092"})
ALERT_TOPIC = "dgwall.fraud.alerts"

def send_alert(rule: str, wallet_id: int, txn: dict, message: str):
    """Print the alert AND publish it to Kafka as JSON."""
    print(f"🚨 {message}")
    alert = {
        "rule": rule,                          # e.g. "LARGE_PAYMENT"
        "wallet_id": wallet_id,
        "transaction_id": txn["transaction_id"],
        "reference_no": txn["reference_no"],
        "amount": txn["amount"],
        "status": txn["status"],
        "event_time": txn["created_at"],
        "message": message,
    }
    producer.produce(
        ALERT_TOPIC,
        key=str(wallet_id),                    # same wallet → same partition → in order
        value=json.dumps(alert),
    )
    producer.poll(0)   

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
            send_alert("LARGE_PAYMENT", txn["from_wallet_id"], txn,
                       f"LARGE PAYMENT: {amount} {txn['currency_code']} "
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
            #print(f"🚨 VELOCITY: wallet {wallet_id} made {len(times)} payments in {VELOCITY_WINDOW.seconds}s")
             send_alert("VELOCITY", wallet_id, txn, f"VELOCITY: wallet {wallet_id} made {len(times)} payments in {VELOCITY_WINDOW.seconds}s")

        
        # ---- RULE 3: repeated failed payments ----
        if txn["status"] == "failed":
            # TODO 1: add 1 to failed_streak[wallet_id]
            failed_streak[wallet_id] += 1
        else:
            # TODO 2: set failed_streak[wallet_id] back to 0
            failed_streak[wallet_id] = 0

        # TODO 3: if failed_streak[wallet_id] is equal to FAILED_IN_A_ROW_MAX, print:
        #   🚨 FAILED STREAK: wallet 5 has 3 failed payments in a row
        if failed_streak[wallet_id] == FAILED_IN_A_ROW_MAX:
            #print(f"🚨 FAILED STREAK: wallet {wallet_id} has {failed_streak[wallet_id]} failed payments in a row")
            send_alert("FAILED_STREAK", wallet_id, txn,
                       f"FAILED STREAK: wallet {wallet_id} has {failed_streak[wallet_id]} failed payments in a row")

except KeyboardInterrupt:
    print("\nFraud detector stopped.")
finally:
    consumer.close()
    producer.flush()      # make sure every alert reached Kafka before exiting