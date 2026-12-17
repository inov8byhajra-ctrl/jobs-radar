"""Data quality checks. A job with any problem is rejected, not saved to Silver."""

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from config import MAX_FUTURE_DAYS
from transform.normalize import Job


def find_problems(job: Job) -> list[str]:
    """Return a list of problems. An empty list means the job is fine."""
    problems = []

    if not job.title:
        problems.append("empty title")

    if not job.company:
        problems.append("empty company")

    parsed = urlparse(job.url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        problems.append(f"bad url: {job.url!r}")

    latest_allowed = datetime.now(timezone.utc) + timedelta(days=MAX_FUTURE_DAYS)
    if job.posted_at and job.posted_at > latest_allowed:
        problems.append(f"future date: {job.posted_at.isoformat()}")

    return problems
