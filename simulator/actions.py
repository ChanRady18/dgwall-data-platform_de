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


if __name__ == "__main__":
    top_up("U001-USD", Decimal("50.00"))