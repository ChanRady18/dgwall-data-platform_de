import json
from confluent_kafka import Consumer

consumer = Consumer({
    "bootstrap.servers": "localhost:29092",   # outside-Docker address (remember?)
    "group.id": "dgwall-fraud-detector",       # Kafka remembers what this group has read
    "auto.offset.reset": "latest",             # start with NEW messages only
})
consumer.subscribe(["dgwall.wallet.transactions"])

print("🕵️ Fraud detector started. Waiting for transactions... (Ctrl+C to stop)")

try:
    while True:
        msg = consumer.poll(1.0)          # wait up to 1 second for a message
        if msg is None:
            continue                      # nothing new yet
        if msg.error():
            print("⚠️ Kafka error:", msg.error())
            continue
        if msg.value() is None:
            continue                      # empty message (after a delete), skip it

        event = json.loads(msg.value())

        # TODO 1: we only care about NEW transactions.
        #   If event["op"] is not "c", skip this message (use continue)
        if event["op"] != "c" :
            continue

        txn = event["after"]

        # TODO 2: print one line per transaction, for example:
        #   📥 payment | completed | 23.40 | from wallet 5
        #   use txn["txn_type"], txn["status"], txn["amount"], txn["from_wallet_id"]
        print(f"📥 {txn['txn_type']} | {txn['status']} | {txn['amount']} | from wallet {txn['from_wallet_id']}")

except KeyboardInterrupt:
    print("\nFraud detector stopped.")
finally:
    consumer.close()