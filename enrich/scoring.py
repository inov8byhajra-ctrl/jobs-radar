"""Match score (0-100) of a job against my skills.

Computed in plain Python, not by the LLM, so it is free, repeatable and explainable.
"""

import re

from config import MY_SKILLS
from enrich.llm_extract import JobInsights

# Points for each part; together they add up to 100.
SKILLS_POINTS = 60
SENIORITY_POINTS = {"intern": 25, "junior": 25, "mid": 15, "unknown": 10, "senior": 0, "lead": 0}
ELIGIBLE_POINTS = {"yes": 15, "unknown": 7}


def find_matched_skills(text: str) -> list[str]:
    """My skills that appear as whole words in the text (case ignored)."""
    text = text.lower()
    return [skill for skill in MY_SKILLS if re.search(rf"\b{re.escape(skill)}\b", text)]


def prescore(title: str, tags: list[str], description: str) -> int:
    """Cheap score BEFORE the LLM: how many of my skills the posting mentions."""
    return len(find_matched_skills(f"{title} {' '.join(tags)} {description}"))


def score_job(insights: JobInsights) -> tuple[int, list[str]]:
    """Return (score, matched skills)."""
    if insights.pakistan_eligible == "no":
        return 0, []  # cannot apply from Pakistan, so the job is useless to me

    job_skills = " | ".join(insights.skills)
    matched = find_matched_skills(job_skills)

    skill_part = 0
    if insights.skills:
        skill_part = round(SKILLS_POINTS * len(matched) / len(insights.skills))

    score = (skill_part
             + SENIORITY_POINTS[insights.seniority]
             + ELIGIBLE_POINTS[insights.pakistan_eligible])
    return min(score, 100), matched
