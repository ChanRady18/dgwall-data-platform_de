import random
import time
from decimal import Decimal
from db import get_connection
from actions import top_up, pay_merchant


def load_wallets(wallet_type: str) -> list[str]:
    """Return all active USD wallet numbers of one type, e.g. 'personal' or 'merchant'."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT wallet_number FROM wallets
                   WHERE wallet_type = %s AND currency_code = 'USD' AND status = 'active'
                   ORDER BY wallet_number""",
                (wallet_type,))
            return [row[0] for row in cur.fetchall()]


def random_amount(low: int, high: int) -> Decimal:
    """Random money amount with 2 decimals, e.g. 12.37"""
    cents = random.randint(low * 100, high * 100)
    return (Decimal(cents) / 100).quantize(Decimal("0.01"))

def main():

    # ---- simulator settings ----
    PAYMENT_WEIGHT = 70        # % of actions that are payments
    TOPUP_WEIGHT   = 30        # % of actions that are top-ups
    PAYMENT_MIN, PAYMENT_MAX = 1, 50
    TOPUP_MIN,   TOPUP_MAX   = 10, 100

    users = load_wallets("personal")
    # TODO 1: load the merchant wallets (one line, same as users)
    merchants = load_wallets("merchant")

    print(f"Simulator started: {len(users)} users, {len(merchants)} merchants. Ctrl+C to stop.")
    count = 0

    while True:
        action = random.choices(["payment", "top_up"], weights=[PAYMENT_WEIGHT, TOPUP_WEIGHT])[0]

        try:
            if action == "payment":
                pay_merchant(random.choice(users), random.choice(merchants), random_amount(PAYMENT_MIN, PAYMENT_MAX))
            else:
                top_up(random.choice(users), random_amount(TOPUP_MIN, TOPUP_MAX))
            count += 1
            if count % 10 == 0:                                   # ← NEW
                print(f"--- {count} transactions so far ---")     # ← NEW
        except Exception as e:
            print(f"⚠️ error: {e}")

        time.sleep(random.uniform(1, 2))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")