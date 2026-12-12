
# DGWall Data Platform

A data engineering portfolio project for **DGWall**, a fictional digital wallet in Cambodia.

A Python simulator creates live payments in PostgreSQL. Next, the data will stream through CDC and Kafka into a modern data platform.

## Tech stack

PostgreSQL 16 · Docker · Python · Git

## How to run

```bash
cp .env.example .env                 # set your user and password
docker compose up -d                 # Postgres on port 5433
cat sql/01_schema.sql | docker exec -i dgwall-postgres psql -U your_user -d dgwall_core
cat sql/02_seed.sql   | docker exec -i dgwall-postgres psql -U your_user -d dgwall_core
pip install -r requirements.txt
python simulator/run.py              # Ctrl+C to stop
```

## Key rule

The total of all wallets in each currency is always **0**. Money never appears or disappears.

## Local setup
- PostgreSQL runs on port **5433** (5432 is often used by a local Postgres install)
