"""Database behaviour, using a throwaway in-memory SQLite: idempotency,
incremental loads, retention and sent-state tracking."""

import json

import pytest

from db.database import get_connection, init_db, prune_bronze, save_bronze_jobs
from transform.load_silver import load_silver

REMOTIVE_JOB = {
    "id": 1, "title": "Data Engineer", "company_name": "Acme", "tags": ["python"],
    "publication_date": "2026-12-14T10:00:00", "url": "https://remotive.com/1",
}
REMOTEOK_SAME_JOB = {  # same company + title on another board
    "id": "77", "position": "Data Engineer", "company": "ACME", "tags": [],
    "date": "2026-12-14T10:00:00+00:00", "url": "https://remoteok.com/77",
}
NOT_A_DATA_JOB = {
    "id": 2, "title": "Copywriter", "company_name": "Words", "tags": ["writing"],
    "publication_date": "2026-12-14T10:00:00", "url": "https://remotive.com/2",
}


@pytest.fixture
def conn():
    connection = get_connection(":memory:")
    init_db(connection)
    yield connection
    connection.close()


def silver_count(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM silver_jobs").fetchone()[0]


def test_cross_source_duplicate_is_stored_once(conn):
    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB, NOT_A_DATA_JOB])
    save_bronze_jobs(conn, "remoteok", [REMOTEOK_SAME_JOB])

    stats = load_silver(conn)

    assert silver_count(conn) == 1
    assert stats["remotive"]["new"] == 1
    assert stats["remotive"]["filtered_out"] == 1
    assert stats["remoteok"]["duplicate"] == 1


def test_rerun_is_idempotent_and_incremental(conn):
    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB])
    load_silver(conn)

    assert load_silver(conn) == {}            # watermark: nothing new to read
    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB])  # same job fetched again tomorrow
    load_silver(conn)
    assert silver_count(conn) == 1            # still one row


def test_bad_raw_row_is_rejected_not_crashing(conn):
    save_bronze_jobs(conn, "remotive", [{"id": 5, "title": "Data Engineer"}])  # no company/url
    stats = load_silver(conn)
    assert stats["remotive"]["rejected"] == 1
    assert silver_count(conn) == 0


def test_retention_keeps_unprocessed_rows(conn):
    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB])
    load_silver(conn)                         # row 1 processed
    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB])  # row 2 not processed yet
    with conn:
        conn.execute("UPDATE bronze_jobs SET fetched_at = '2000-01-01T00:00:00+00:00'")

    assert prune_bronze(conn, keep_days=3) == 1
    remaining = [r[0] for r in conn.execute("SELECT id FROM bronze_jobs")]
    assert remaining == [2]


def test_sent_jobs_are_not_emailed_twice(conn, monkeypatch):
    import deliver.email_digest as mail

    save_bronze_jobs(conn, "remotive", [REMOTIVE_JOB])
    load_silver(conn)
    with conn:
        conn.execute(
            "INSERT INTO gold_jobs VALUES ('remotive:1', ?, 'junior', 'yes', 'ok', ?, 80, 'test', 'now', NULL)",
            (json.dumps(["python"]), json.dumps(["python"])),
        )
    sent = []
    monkeypatch.setattr(mail, "send_email", lambda message: sent.append(message))

    assert mail.send_top_jobs(conn) == 1
    assert mail.send_top_jobs(conn) == 0      # already marked sent_at
    assert sent[0]["Subject"].startswith("Jobs Radar: 1 new match ")
