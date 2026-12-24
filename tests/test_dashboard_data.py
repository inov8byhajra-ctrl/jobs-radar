"""The dashboard's data layer, on a throwaway database file."""

from contextlib import closing

from dashboard.data import read_jobs
from db.database import get_connection, init_db


def add_scored_job(conn, job_id: str, title: str, score: int) -> None:
    conn.execute(
        "INSERT INTO silver_jobs (job_id, source, title, company, url, dedup_key, first_seen_at) "
        "VALUES (?, 'remotive', ?, 'Acme', 'https://example.com', ?, '2026-12-24')",
        (job_id, title, job_id),
    )
    conn.execute(
        "INSERT INTO gold_jobs VALUES (?, '[]', 'junior', 'yes', 'ok', '[]', ?, 'test', 'now', NULL)",
        (job_id, score),
    )


def test_jobs_come_best_match_first(tmp_path):
    db_path = tmp_path / "test.db"
    with closing(get_connection(db_path)) as conn:
        init_db(conn)
        with conn:
            add_scored_job(conn, "remotive:1", "Weak match", 20)
            add_scored_job(conn, "remotive:2", "Strong match", 80)

    jobs = read_jobs(db_path)

    assert [job["title"] for job in jobs] == ["Strong match", "Weak match"]
    assert jobs[0]["match_score"] == 80
