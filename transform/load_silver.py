"""Bronze -> Silver: normalize, quality-check, filter, dedup, insert.

Incremental: only Bronze rows newer than the last processed id are read.
Idempotent: INSERT OR IGNORE on dedup_key means re-running never adds duplicates.
"""

import json
import logging
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone

from pydantic import ValidationError

from transform.dedupe import make_dedup_key
from transform.filters import should_keep
from transform.normalize import normalize
from transform.quality import find_problems

logger = logging.getLogger(__name__)

WATERMARK_KEY = "silver_last_bronze_id"

INSERT_SQL = """
    INSERT OR IGNORE INTO silver_jobs (
        job_id, source, title, company, location, tags, salary_min, salary_max,
        posted_at, url, description, dedup_key, first_seen_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def _get_watermark(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT value FROM pipeline_state WHERE key = ?", (WATERMARK_KEY,)
    ).fetchone()
    return int(row[0]) if row else 0


def _set_watermark(conn: sqlite3.Connection, bronze_id: int) -> None:
    conn.execute(
        "INSERT INTO pipeline_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (WATERMARK_KEY, str(bronze_id)),
    )


def load_silver(conn: sqlite3.Connection) -> dict[str, Counter]:
    """Process new Bronze rows.

    Returns counts per source, e.g. {'remoteok': Counter({'new': 3, 'duplicate': 1})}.
    """
    stats = defaultdict(Counter)
    last_id = _get_watermark(conn)
    rows = conn.execute(
        "SELECT id, source, raw_json FROM bronze_jobs WHERE id > ? ORDER BY id",
        (last_id,),
    ).fetchall()

    if not rows:
        return dict(stats)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with conn:  # one transaction: Silver rows and the watermark move together
        for bronze_id, source, raw_json in rows:
            counts = stats[source]
            counts["read"] += 1

            try:
                job = normalize(source, json.loads(raw_json))
            except (KeyError, ValidationError) as error:
                counts["rejected"] += 1
                logger.warning("bronze id %d (%s): cannot normalize: %r",
                               bronze_id, source, error)
                continue

            problems = find_problems(job)
            if problems:
                counts["rejected"] += 1
                logger.warning("%s: rejected by quality checks: %s", job.job_id, problems)
                continue

            if not should_keep(job):
                counts["filtered_out"] += 1
                continue

            cursor = conn.execute(
                INSERT_SQL,
                (
                    job.job_id,
                    job.source,
                    job.title,
                    job.company,
                    job.location,
                    json.dumps(job.tags),
                    job.salary_min,
                    job.salary_max,
                    job.posted_at.isoformat() if job.posted_at else None,
                    job.url,
                    job.description,
                    make_dedup_key(job),
                    now,
                ),
            )
            # rowcount is 1 if the row went in, 0 if OR IGNORE skipped it.
            counts["new" if cursor.rowcount == 1 else "duplicate"] += 1

        _set_watermark(conn, rows[-1][0])

    return dict(stats)
