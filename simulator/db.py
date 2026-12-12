import os
import psycopg
from dotenv import load_dotenv

load_dotenv()  # reads the .env file

def get_connection():
    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        dbname=os.getenv("POSTGRES_DB"),
        options="-c search_path=wallet,public",
    )

if __name__ == "__main__":
    with get_connection() as conn:
        with conn.cursor() as cur:
            
            cur.execute("SELECT wallet_number, SUM(balance) FROM wallet.wallets group by wallet_number")
            for row in cur.fetchall():
                print(row)

            cur.execute("SELECT SUM(balance) FROM wallet.wallets")
            print("Total:", cur.fetchone()[0])