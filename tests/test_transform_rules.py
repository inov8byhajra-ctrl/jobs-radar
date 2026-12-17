"""Dedup key, filters and quality checks."""

from datetime import datetime, timedelta, timezone

from tests.helpers import make_job
from transform.dedupe import make_dedup_key
from transform.filters import should_keep
from transform.quality import find_problems

# ---- dedup ----

def test_same_job_on_two_boards_has_same_key():
    a = make_job(source="remotive", company="Acme Inc", title="Data Engineer")
    b = make_job(source="remoteok", company="  ACME INC ", title="data engineer")
    assert make_dedup_key(a) == make_dedup_key(b)


def test_different_company_gives_different_key():
    assert make_dedup_key(make_job(company="Acme")) != make_dedup_key(make_job(company="Beta"))


# ---- filters ----

def test_data_job_is_kept():
    assert should_keep(make_job(title="Senior BI Developer", tags=[]))


def test_bi_inside_another_word_does_not_count():
    # "mobile" contains "bi" but is not a data job: \b word boundary protects us
    assert not should_keep(make_job(title="Mobile Engineer", tags=["ios"]))


def test_office_job_is_dropped_even_if_data():
    assert not should_keep(make_job(title="Data Engineer", remote=False))


# ---- quality ----

def test_good_job_has_no_problems():
    assert find_problems(make_job()) == []


def test_empty_title_and_bad_url_are_reported():
    problems = find_problems(make_job(title="   ", url="ftp://nope"))
    assert "empty title" in problems
    assert any(p.startswith("bad url") for p in problems)


def test_far_future_date_is_reported():
    future = datetime.now(timezone.utc) + timedelta(days=30)
    assert any(p.startswith("future date") for p in find_problems(make_job(posted_at=future)))
