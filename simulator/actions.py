from decimal import Decimal
import uuid
from db import get_connection

def top_up(wallet_number: str, amount: Decimal):
    """Move money from SYS-BANK-USD into a user's wallet."""
    ref = "TOP-" + uuid.uuid4().hex[:10].upper()     # unique reference
    idem = str(uuid.uuid4())                          # unique idempotency key

    with get_connection() as conn:
        with conn.transaction():          # = BEGIN ... COMMIT (ROLLBACK on error)
            with conn.cursor() as cur:
                # 1) find both wallets
                cur.execute("SELECT wallet_id FROM wallets WHERE wallet_number = 'SYS-BANK-USD'")
                bank_id = cur.fetchone()[0]

                # TODO 1: get the wallet_id of the user wallet (use %s, not an f-string!)
                cur.execute( "SELECT wallet_id FROM wallets WHERE wallet_number = %s", (wallet_number,))
                user_id = cur.fetchone()[0]

                # 2) record the transaction
                # TODO 2: INSERT INTO transactions (...) VALUES (%s, %s, ...)
                #         type 'top_up', channel 'bank', status 'completed', currency 'USD', completed_at now()

                cur.execute("""INSERT INTO transactions (reference_no, idempotency_key, txn_type, channel, status,from_wallet_id, to_wallet_id, currency_code, amount, completed_at)
                            VALUES
                             (%s, %s, 'top_up', 'bank', 'completed', %s, %s, 'USD', %s, now())
                            """,
                            (ref, idem, bank_id, user_id, amount)
                )

                # 3) move the money
                # TODO 3: UPDATE the bank wallet  (balance - amount)
                cur.execute("UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s",(amount, bank_id))
            
                # TODO 4: UPDATE the user wallet  (balance + amount)

                cur.execute("UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s", (amount, user_id))

    print(f"✅ {ref}: top-up {amount} USD → {wallet_number}")


def pay_merchant(user_wallet: str, merchant_wallet: str, amount: Decimal):
    """User pays a merchant. Merchant pays the fee (merchant_fee_rates)."""
    ref = "PAY-" + uuid.uuid4().hex[:10].upper()
    idem = str(uuid.uuid4())

    with get_connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                # 1) lock the user wallet and read its id + balance
                cur.execute(
                    "SELECT wallet_id, balance FROM wallets WHERE wallet_number = %s FOR UPDATE",
                    (user_wallet,))
                user_wallet_id, user_balance = cur.fetchone()

                # 2) merchant wallet id + fee rate (JOIN wallets → merchant_fee_rates)
                cur.execute("""
                    SELECT w.wallet_id, f.percent_rate
                    FROM wallets w
                    JOIN merchant_fee_rates f
                      ON f.merchant_id = w.merchant_id AND f.currency_code = w.currency_code
                    WHERE w.wallet_number = %s""", (merchant_wallet,))
                merchant_wallet_id, percent_rate = cur.fetchone()

                # 3) fee wallet id
                # TODO 1: get wallet_id of 'SYS-FEE-USD' into fee_wallet_id
                cur.execute("SELECT wallet_id FROM wallets WHERE wallet_number = 'SYS-FEE-USD'")
                fee_wallet_id = cur.fetchone()[0]
                # 4) calculate the fee, rounded to 2 decimals
                fee = (amount * percent_rate / 100).quantize(Decimal("0.01"))

                # 5) not enough money → record a FAILED payment and stop
                if user_balance < amount:
                    # TODO 2: INSERT into transactions with:
                    #   type 'payment', channel 'qr_scan', status 'failed',
                    #   from user_wallet_id, to merchant_wallet_id, 'USD', amount,
                    #   fee_percent = percent_rate, fee_amount = fee, fee_paid_by = 'merchant',
                    #   failure_reason = 'insufficient_balance'
                    cur.execute("""
                        INSERT INTO transactions
                            (reference_no, idempotency_key, txn_type, channel, status,
                             from_wallet_id, to_wallet_id, currency_code, amount,
                             fee_percent, fee_amount, fee_paid_by, failure_reason)
                        VALUES
                            (%s, %s, 'payment', 'qr_scan', 'failed',
                             %s, %s, 'USD', %s,
                             %s, %s, 'merchant', 'insufficient_balance')
                        """,
                         (ref, idem, user_wallet_id, merchant_wallet_id, amount, percent_rate, fee)  # ← TODO 2: 7 values, in order
                    )
                    print(f"❌ {ref}: payment {amount} failed, balance only {user_balance}")
                    return

                # 6) record the COMPLETED payment
                # TODO 3: same INSERT as TODO 2, but status 'completed',
                #   completed_at = now(), and no failure_reason
                cur.execute("""
                    INSERT INTO transactions
                        (reference_no, idempotency_key, txn_type, channel, status,
                         from_wallet_id, to_wallet_id, currency_code, amount,
                         fee_percent, fee_amount, fee_paid_by, completed_at)
                    VALUES
                        (%s, %s, 'payment', 'qr_scan', 'completed',
                         %s, %s, 'USD', %s,
                         %s, %s, 'merchant', now())
                    """,
                    (ref, idem, user_wallet_id, merchant_wallet_id, amount, percent_rate, fee)     # ← same 7 values as TODO 2
                )

                # 7) move the money (3 UPDATEs)
                # TODO 4: user wallet      balance - amount
                                # TODO 4: user pays the full amount
                cur.execute("UPDATE wallets SET balance = balance - %s WHERE wallet_id = %s",(amount, user_wallet_id))

                # TODO 5: merchant wallet  balance + (amount - fee)
                cur.execute("UPDATE wallets SET balance = balance + (%s - %s) WHERE wallet_id = %s",(amount, fee, merchant_wallet_id))               
                
                 # TODO 6: fee wallet       balance + fee
                cur.execute("UPDATE wallets SET balance = balance + %s WHERE wallet_id = %s",(fee, fee_wallet_id))


    print(f"✅ {ref}: {user_wallet} paid {amount} to {merchant_wallet} (fee {fee})")




if __name__ == "__main__":
  #  top_up("U001-USD", Decimal("50.00"))

    pay_merchant("U001-USD", "M001-USD", Decimal("10.00"))    # should succeed
    pay_merchant("U002-USD", "M001-USD", Decimal("500.00"))  