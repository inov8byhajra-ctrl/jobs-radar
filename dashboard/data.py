"""Get jobs for the dashboard. No Streamlit here, so it is easy to test."""

import gzip
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import requests

# The daily GitHub Actions run saves the newest database here (public repo).
DB_URL = ("https://raw.githubusercontent.com/inov8byhajra-ctrl/jobs-radar/"
          "data/jobs_radar.db.gz")
TIMEOUT_SECONDS = 60

JOBS_SQL = """
    SELECT g.match_score, s.title, s.company, g.seniority,
           g.pakistan_eligible, s.url
    FROM gold_jobs AS g
    JOIN silver_jobs AS s ON s.job_id = g.job_id
    ORDER BY g.match_score DESC, s.first_seen_at DESC
"""


def read_jobs(db_path) -> list[dict]:
    """All scored jobs, best match first."""
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row  # rows know their column names
        return [dict(row) for row in conn.execute(JOBS_SQL)]


def download_jobs() -> list[dict]:
    """Download the newest database and read its jobs."""
    response = requests.get(DB_URL, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "jobs_radar.db"
        db_path.write_bytes(gzip.decompress(response.content))
        return read_jobs(db_path)
