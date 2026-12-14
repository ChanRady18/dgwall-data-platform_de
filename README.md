# DGWall Data Platform

An end-to-end data platform for **DGWall**, a fictional digital wallet in Cambodia: live payments, real-time CDC streaming, fraud detection, a Parquet lakehouse, a double-entry ledger with automatic reconciliation, scheduling and a dashboard.

## Architecture

```mermaid
flowchart LR
    SIM[Python simulator] --> PG[(PostgreSQL 16)]
    PG -- CDC --> DBZ[Debezium]
    DBZ --> K[Kafka]
    K --> FRAUD[Fraud detector]
    FRAUD -- alerts --> K
    K --> BRONZE[(Parquet lake<br/>bronze)]
    BRONZE --> DBT[dbt + DuckDB<br/>silver + gold]
    PREFECT[Prefect<br/>every 15 min] -. runs .-> DBT
    DBT --> DASH[Streamlit dashboard]
```

## Dashboard

![DGWall dashboard](docs/dashboard.png)

## What it does

- **Payment system:** users top up, pay merchants by QR (1.5% merchant fee) and can fail on low balance. Every money movement runs in one database transaction with row locking (`SELECT … FOR UPDATE`).
- **Real-time CDC:** Debezium reads the PostgreSQL WAL and streams every insert and update to Kafka in under 1 second. Passwords and ID numbers are excluded at the source.
- **Fraud detection:** a Kafka consumer applies 3 rules (large payment, velocity in a 30-second event-time window, failed-payment streak) and publishes alerts to their own topic.
- **Lakehouse:** Kafka events are written to Parquet in batches (size *or* time), committing offsets only after the file is written (at-least-once, no data loss).
- **dbt models:** silver tables deduplicate CDC events (latest record per key); gold builds a **double-entry ledger** and a **wallet reconciliation**.
- **Data tests:** debits = credits for every transaction, every wallet balance = its ledger, fees match the rate to the cent, no duplicates.
- **Orchestration:** Prefect runs `dbt build` every 15 minutes with retries; a failed test fails the run.
- **Dashboard:** payments, fee revenue, failure rate, fraud alerts and reconciliation status.

## Results

| Check | Result |
|---|---|
| Transactions processed | 12,000+ |
| Source (Postgres) vs lake (Parquet) | exact match, every row and every cent |
| Wallets reconciled to the ledger | 9 / 9, 0 breaks |
| dbt tests | 12 / 12 passing |
| CDC latency (database → Kafka) | ~0.6 seconds |

## Tech stack

PostgreSQL 16 · Debezium 3.0 · Apache Kafka (KRaft) · Python · Parquet (pyarrow) · DuckDB · dbt · Prefect · Streamlit · Docker · Git

## How to run

```bash
# 1. start PostgreSQL, Kafka, Debezium and Kafka UI
cp .env.example .env                                   # set your user and password
docker compose up -d

# 2. create the tables and starting data
cat sql/01_schema.sql | docker exec -i dgwall-postgres psql -U <user> -d dgwall_core
cat sql/02_seed.sql   | docker exec -i dgwall-postgres psql -U <user> -d dgwall_core

# 3. register the CDC connector (copy the example and set the password first)
curl -X POST -H "Content-Type: application/json" \
     --data @connectors/dgwall-postgres.json http://localhost:8083/connectors

# 4. install Python packages
pip install -r requirements.txt

# 5. run the pipeline (one terminal each)
python lakehouse/bronze_writer.py                      # Kafka -> Parquet
python fraud/fraud_detector.py                         # real-time fraud rules
python simulator/run.py                                # live payments

# 6. transform, test and schedule
cd dbt && dbt build && cd ..
prefect server start                                   # UI: http://127.0.0.1:4200
python orchestration/pipeline_flow.py --schedule       # every 15 minutes

# 7. dashboard
streamlit run dashboard/app.py                         # http://localhost:8501
```

Kafka UI: http://localhost:8080

## Project structure

```
├── docker-compose.yml      PostgreSQL, Kafka, Debezium, Kafka UI
├── sql/                    schema (constraints, triggers) and seed data
├── simulator/              payment engine and live simulator
├── connectors/             Debezium connector config (example)
├── fraud/                  real-time fraud detector
├── lakehouse/              Kafka -> Parquet writer and lake queries
├── dbt/                    silver + gold models and data tests
├── orchestration/          Prefect flow and schedule
└── dashboard/              Streamlit dashboard
```

## Key rule

The total of all wallets in each currency is always **0**. Money never appears or disappears, and the reconciliation proves it every 15 minutes.