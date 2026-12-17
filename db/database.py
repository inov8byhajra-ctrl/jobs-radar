"""SQLite helpers: open the database, create tables, save raw (Bronze) jobs."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "jobs_radar.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path=DB_PATH) -> sqlite3.Connection:
    """Open the SQLite database file (it is created if it does not exist)."""
    return sqlite3.connect(db_path)


def init_db(conn: sqlite3.Connection) -> None:
    """Create all tables from schema.sql. Safe to run many times."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(schema_sql)


def save_bronze_jobs(conn: sqlite3.Connection, source: str, jobs: list[dict]) -> int:
    """Insert each raw job as one row in bronze_jobs. Returns how many were saved."""
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [(source, json.dumps(job, ensure_ascii=False), fetched_at) for job in jobs]

    with conn:  # one transaction: all rows are saved, or none are 
        conn.executemany(
            "INSERT INTO bronze_jobs (source, raw_json, fetched_at) VALUES (?, ?, ?)",
            rows,
        )
    return len(rows)


def prune_bronze(conn: sqlite3.Connection, keep_days: int) -> int:
    """Delete old Bronze rows that Silver already processed. Returns rows deleted.

    Rows newer than the Silver watermark are never deleted, even if old,
    because they have not been turned into Silver yet.
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat(timespec="seconds")
    row = conn.execute(
        "SELECT value FROM pipeline_state WHERE key = 'silver_last_bronze_id'"
    ).fetchone()
    processed_up_to = int(row[0]) if row else 0

    with conn:
        deleted = conn.execute(
            "DELETE FROM bronze_jobs WHERE fetched_at < ? AND id <= ?",
            (cutoff, processed_up_to),
        ).rowcount

    if deleted:
        conn.execute("VACUUM")  # actually shrink the file; DELETE alone leaves empty space
    return deleted


if __name__ == "__main__":
    # Self-test in a throwaway in-memory database, so no junk goes into the real file.
    conn = get_connection(":memory:")
    init_db(conn)

    fake_jobs = [
        {"title": "Junior Data Engineer", "company_name": "TestCo"},
        {"title": "SQL Analyst", "company_name": "DemoCorp"},
    ]
    saved = save_bronze_jobs(conn, "test", fake_jobs)
    print(f"saved {saved} fake jobs")

    for row in conn.execute("SELECT id, source, raw_json, fetched_at FROM bronze_jobs"):
        print(row)

    conn.close()
