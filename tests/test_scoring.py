"""Match score rules. MY_SKILLS is replaced in each test, so editing config.py
never breaks these tests."""

import pytest

from enrich.llm_extract import JobInsights
from enrich.scoring import score_job


@pytest.fixture(autouse=True)
def fixed_skills(monkeypatch):
    monkeypatch.setattr("enrich.scoring.MY_SKILLS", ["python", "sql", "data analysis"])


def insights(**overrides) -> JobInsights:
    fields = {"skills": ["python", "sql", "airflow", "aws"], "seniority": "junior",
              "pakistan_eligible": "unknown", "summary": "x"}
    fields.update(overrides)
    return JobInsights(**fields)


def test_score_adds_up_the_three_parts():
    score, matched = score_job(insights())
    # skills 2 of 4 -> 30, junior -> 25, eligibility unknown -> 7
    assert score == 62
    assert matched == ["python", "sql"]


def test_not_eligible_from_pakistan_scores_zero():
    score, matched = score_job(insights(pakistan_eligible="no"))
    assert (score, matched) == (0, [])


def test_perfect_match_never_goes_above_100():
    score, _ = score_job(insights(skills=["python", "sql"], seniority="intern",
                                  pakistan_eligible="yes"))
    assert score == 100


def test_no_skills_listed_gives_no_skill_points():
    score, _ = score_job(insights(skills=[], seniority="senior", pakistan_eligible="yes"))
    assert score == 15


def test_multi_word_skill_matches_as_a_phrase():
    _, matched = score_job(insights(skills=["data analysis", "excel"]))
    assert matched == ["data analysis"]
