"""Build the key that tells us two postings are the same job."""

import hashlib

from transform.normalize import Job


def make_dedup_key(job: Job) -> str:
    """sha256 of 'company|title', lower-cased, so the same job on two boards matches."""
    text = job.company.strip().lower() + "|" + job.title.strip().lower()
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
