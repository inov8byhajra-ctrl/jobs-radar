"""Decide which jobs we keep: remote AND data related."""

import re

from config import DATA_KEYWORDS
from transform.normalize import Job

# \b = word boundary, so "bi" matches "BI Developer" but not "mobile".
_KEYWORD_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(word) for word in DATA_KEYWORDS) + r")\b",
    re.IGNORECASE,
)


def is_data_job(job: Job) -> bool:
    text = job.title + " " + " ".join(job.tags)
    return _KEYWORD_PATTERN.search(text) is not None


def should_keep(job: Job) -> bool:
    return job.remote and is_data_job(job)
