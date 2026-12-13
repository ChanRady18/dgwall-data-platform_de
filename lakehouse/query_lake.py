import duckdb

con = duckdb.connect()

def show(title, sql):
    print(f"\n=== {title} ===")
    print(con.sql(sql))

# 1) how many rows per table in the lake?
show("Rows per table", """
    SELECT 'transactions' AS tbl, COUNT(*) AS rows FROM 'lake/bronze/transactions/*/*.parquet'
    UNION ALL
    SELECT 'wallets',      COUNT(*) FROM 'lake/bronze/wallets/*/*.parquet'
    UNION ALL
    SELECT 'alerts',       COUNT(*) FROM 'lake/bronze/alerts/*/*.parquet'
""")

# 2) transactions by type and status (bronze is text → CAST to a number)
show("Transactions by type and status", """
    SELECT txn_type, status,
           COUNT(DISTINCT transaction_id)        AS txns,
           SUM(CAST(amount AS DECIMAL(18,2)))   AS total_amount
    FROM 'lake/bronze/transactions/*/*.parquet'
    WHERE _op IN ('r', 'c')
    GROUP BY 1, 2 ORDER BY 1, 2
""")

# 3) fraud alerts by rule
show("Fraud alerts by rule", """
    SELECT rule, COUNT(*) AS alerts
    FROM 'lake/bronze/alerts/*/*.parquet'
    GROUP BY 1 ORDER BY 2 DESC
""")