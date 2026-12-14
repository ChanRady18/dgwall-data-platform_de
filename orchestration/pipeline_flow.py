"""DE-108: run the dbt pipeline automatically, on a schedule, with checks."""
import subprocess
import sys
from pathlib import Path

import duckdb
from prefect import flow, task, get_run_logger

PROJECT = Path(__file__).resolve().parent.parent      # the repo folder
DBT_DIR = PROJECT / "dbt"
DUCKDB_FILE = DBT_DIR / "dgwall.duckdb"


@task(retries=2, retry_delay_seconds=30)
def run_dbt_build():
    """Build all models and run all tests. Fails if any model or test fails."""
    logger = get_run_logger()
    result = subprocess.run(
        ["dbt", "build"], cwd=DBT_DIR, capture_output=True, text=True
    )
    logger.info(result.stdout[-3000:])           # last part of the dbt output
    if result.returncode != 0:
        raise RuntimeError("dbt build failed - check the test results above")


@task
def report_reconciliation():
    """Read the gold table and log a short summary."""
    logger = get_run_logger()
    con = duckdb.connect(str(DUCKDB_FILE), read_only=True)
    breaks = con.execute(
        "select count(*) from wallet_reconciliation where recon_status = 'BREAK'"
    ).fetchone()[0]
    fees = con.execute(
        "select wallet_balance from wallet_reconciliation where wallet_number = 'SYS-FEE-USD'"
    ).fetchone()[0]
    con.close()
    logger.info(f"Reconciliation: {breaks} breaks | DGWall fee revenue: {fees} USD")
    return breaks


@flow(name="dgwall-daily-pipeline")
def dgwall_pipeline():
    run_dbt_build()
    report_reconciliation()


if __name__ == "__main__":
    if "--schedule" in sys.argv:
        dgwall_pipeline.serve(name="every-15-minutes", cron="*/15 * * * *")
    else:
        dgwall_pipeline()          # run once now