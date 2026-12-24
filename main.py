"""Run the pipeline: sources -> Bronze -> Silver -> Gold (LLM + score) -> email.

One failing source is logged and skipped; the others still run.
Exit code 1 when every source failed or the email could not be sent, so a
scheduler can flag the run.
"""

import logging
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from config import BRONZE_RETENTION_DAYS
from db.database import get_connection, init_db, prune_bronze, save_bronze_jobs
from deliver.email_digest import DeliveryError, send_top_jobs
from enrich.llm_extract import get_provider
from enrich.load_gold import load_gold
from ingest.arbeitnow import fetch_arbeitnow_jobs
from ingest.remoteok import fetch_remoteok_jobs
from ingest.remotive import fetch_remotive_jobs
from transform.load_silver import load_silver

logger = logging.getLogger("pipeline")

LOG_FILE = Path(__file__).resolve().parent / "logs" / "pipeline.log"

# source name -> function that fetches its raw jobs
SOURCES = {
    "remotive": fetch_remotive_jobs,
    "remoteok": fetch_remoteok_jobs,
    "arbeitnow": fetch_arbeitnow_jobs,
}


def setup_logging() -> None:
    """Send log lines to the terminal and to logs/pipeline.log."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )


def run_bronze(conn) -> dict[str, dict]:
    """Fetch each source on its own, so one failure cannot stop the others."""
    report = {}
    for source_name, fetch_jobs in SOURCES.items():
        try:
            jobs = fetch_jobs()
        except Exception:
            # Broad on purpose: this is the boundary of one source. Any error
            # here (network, bad JSON, changed API) must not kill the run.
            logger.exception("%s: fetch failed, skipping this source", source_name)
            report[source_name] = {"status": "FAILED", "fetched": 0}
            continue

        saved = save_bronze_jobs(conn, source_name, jobs)
        logger.info("%s: saved %d raw jobs to bronze", source_name, saved)
        report[source_name] = {"status": "ok", "fetched": saved}
    return report


def log_summary(bronze_report: dict, silver_stats: dict) -> None:
    logger.info("%-10s %-7s %8s %5s %5s %9s %9s",
                "source", "status", "fetched", "new", "dup", "filtered", "rejected")
    for source_name, bronze in bronze_report.items():
        silver = silver_stats.get(source_name, {})
        logger.info("%-10s %-7s %8d %5d %5d %9d %9d",
                    source_name, bronze["status"], bronze["fetched"],
                    silver.get("new", 0), silver.get("duplicate", 0),
                    silver.get("filtered_out", 0), silver.get("rejected", 0))


def run_gold(conn) -> None:
    try:
        provider, settings, api_key, model = get_provider()
    except ValueError as error:
        logger.error("gold: %s, skipping LLM step", error)
        return
    if not api_key:
        logger.warning("gold: %s not set in .env, skipping LLM step", settings["key_env"])
        return
    logger.info("gold: using %s, model %s", provider, model)
    stats = load_gold(conn)
    logger.info("gold: %s", dict(stats))


def run_delivery(conn) -> bool:
    """Send the email. Returns False only when sending was tried and failed."""
    if not (os.getenv("EMAIL_ADDRESS") and os.getenv("EMAIL_APP_PASSWORD")):
        logger.warning("deliver: EMAIL_ADDRESS / EMAIL_APP_PASSWORD not set, skipping")
        return True
    try:
        send_top_jobs(conn)
    except DeliveryError as error:
        # Jobs stay unsent, so they are tried again on the next run.
        logger.error("deliver: email failed: %s", error)
        return False
    return True


def main() -> int:
    load_dotenv()  # read .env into environment variables
    setup_logging()
    started = time.perf_counter()
    logger.info("run started")

    conn = get_connection()
    try:
        init_db(conn)
        bronze_report = run_bronze(conn)
        silver_stats = load_silver(conn)
        log_summary(bronze_report, silver_stats)
        run_gold(conn)
        email_ok = run_delivery(conn)
        deleted = prune_bronze(conn, BRONZE_RETENTION_DAYS)
        logger.info("retention: deleted %d bronze rows older than %d days",
                    deleted, BRONZE_RETENTION_DAYS)
    finally:
        conn.close()

    seconds = time.perf_counter() - started

    failed = [name for name, r in bronze_report.items() if r["status"] == "FAILED"]
    if len(failed) == len(SOURCES):
        logger.error("run finished in %.1fs: ALL sources failed", seconds)
        return 1
    if failed:
        logger.warning("run finished in %.1fs with failed sources: %s", seconds, failed)
    else:
        logger.info("run finished in %.1fs, all sources ok", seconds)

    if not email_ok:
        logger.error("email was not sent, marking this run as failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
