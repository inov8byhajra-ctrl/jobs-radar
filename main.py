"""Run the pipeline: fetch every source into Bronze, then build Silver."""

from db.database import get_connection, init_db, save_bronze_jobs
from ingest.arbeitnow import fetch_arbeitnow_jobs
from ingest.remoteok import fetch_remoteok_jobs
from ingest.remotive import fetch_remotive_jobs
from transform.load_silver import load_silver

# source name -> function that fetches its raw jobs
SOURCES = {
    "remotive": fetch_remotive_jobs,
    "remoteok": fetch_remoteok_jobs,
    "arbeitnow": fetch_arbeitnow_jobs,
}


def run_bronze(conn) -> None:
    for source_name, fetch_jobs in SOURCES.items():
        jobs = fetch_jobs()
        saved = save_bronze_jobs(conn, source_name, jobs)
        print(f"[bronze] {source_name}: saved {saved} raw jobs")


def main() -> None:
    conn = get_connection()
    init_db(conn)
    run_bronze(conn)
    stats = load_silver(conn)
    print(f"[silver] {dict(stats)}")
    conn.close()


if __name__ == "__main__":
    main()
