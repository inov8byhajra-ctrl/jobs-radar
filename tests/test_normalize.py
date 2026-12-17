"""Each source's raw shape must become the same clean Job."""

from datetime import timezone

import pytest

from transform.normalize import normalize


def test_remotive_job_is_normalized():
    raw = {
        "id": 123, "title": "  Data Engineer ", "company_name": "Acme",
        "tags": ["Python", " SQL "], "publication_date": "2026-12-14T20:34:41",
        "candidate_required_location": "Worldwide", "url": "https://remotive.com/x",
    }
    job = normalize("remotive", raw)

    assert job.job_id == "remotive:123"
    assert job.title == "Data Engineer"          # spaces stripped
    assert job.tags == ["python", "sql"]         # cleaned and lower case
    assert job.posted_at.tzinfo == timezone.utc  # naive time treated as UTC
    assert job.remote is True


def test_remoteok_uses_position_and_zero_salary_means_unknown():
    raw = {
        "id": "99", "position": "ETL Developer", "company": "Beta",
        "salary_min": 0, "salary_max": 90000,
        "date": "2026-12-16T14:40:08+00:00", "url": "https://remoteok.com/x",
    }
    job = normalize("remoteok", raw)

    assert job.title == "ETL Developer"
    assert job.salary_min is None
    assert job.salary_max == 90000


def test_arbeitnow_unix_time_and_remote_flag():
    raw = {
        "slug": "bi-dev-1", "title": "BI Developer", "company_name": "Gamma",
        "remote": False, "created_at": 1797514261, "url": "https://arbeitnow.com/x",
    }
    job = normalize("arbeitnow", raw)

    assert job.remote is False
    assert job.posted_at.year == 2026
    assert job.posted_at.tzinfo is not None


def test_missing_required_field_raises():
    with pytest.raises(KeyError):
        normalize("remotive", {"id": 1, "company_name": "Acme", "url": "https://x"})
