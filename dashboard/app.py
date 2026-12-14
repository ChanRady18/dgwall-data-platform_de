"""DE-108: DGWall dashboard (reads the gold/silver tables built by dbt)."""
from pathlib import Path

import duckdb
import streamlit as st

PROJECT = Path(__file__).resolve().parent.parent
DUCKDB_FILE = PROJECT / "dbt" / "dgwall.duckdb"
ALERTS = (PROJECT / "lake" / "bronze" / "alerts" / "*" / "*.parquet").as_posix()


@st.cache_data(ttl=60)                       # re-read the data at most once a minute
def query(sql: str):
    # open, read, close: never keep the file locked, so dbt can still write to it
    with duckdb.connect(str(DUCKDB_FILE), read_only=True) as con:
        return con.execute(sql).df()


st.set_page_config(page_title="DGWall Data Platform", layout="wide")
st.title("DGWall – payments, fees and reconciliation")

# ---- KPI tiles ----
kpi = query("""
    select
        count(*) filter (where txn_type = 'payment' and status = 'completed')  as payments,
        sum(amount) filter (where txn_type = 'payment' and status = 'completed') as payment_volume,
        sum(fee_amount) filter (where txn_type = 'payment' and status = 'completed') as fee_revenue,
        100.0 * count(*) filter (where txn_type = 'payment' and status = 'failed')
              / nullif(count(*) filter (where txn_type = 'payment'), 0)         as failure_rate
    from stg_transactions
""").iloc[0]
breaks = query("select count(*) as n from wallet_reconciliation where recon_status = 'BREAK'").iloc[0]["n"]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Completed payments", f"{int(kpi.payments):,}")
c2.metric("Payment volume", f"${kpi.payment_volume:,.2f}")
c3.metric("Fee revenue", f"${kpi.fee_revenue:,.2f}")
c4.metric("Failure rate", f"{kpi.failure_rate:.1f}%")
c5.metric("Reconciliation breaks", int(breaks), delta="OK" if breaks == 0 else "CHECK",
          delta_color="normal" if breaks == 0 else "inverse")

# ---- payments per hour ----
st.subheader("Payment volume per hour (Phnom Penh time)")
hourly = query("""
    select date_trunc('hour', created_at at time zone 'Asia/Phnom_Penh') as hour,
           sum(amount) as volume
    from stg_transactions
    where txn_type = 'payment' and status = 'completed'
    group by 1 order by 1
""")
st.line_chart(hourly, x="hour", y="volume")

left, right = st.columns(2)

# ---- fraud alerts ----
with left:
    st.subheader("Fraud alerts by rule")
    alerts = query(f"select rule, count(*) as alerts from read_parquet('{ALERTS}') group by 1 order by 2 desc")
    st.bar_chart(alerts, x="rule", y="alerts")

# ---- reconciliation ----
with right:
    st.subheader("Wallet reconciliation")
    st.dataframe(query("""
        select wallet_number, wallet_type, wallet_balance, ledger_balance, difference, recon_status
        from wallet_reconciliation order by wallet_id
    """), hide_index=True)