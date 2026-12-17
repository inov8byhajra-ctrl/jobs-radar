"""Silver -> Gold: pick the most promising new jobs, ask the LLM about them, score them.

Cost control: only MAX_LLM_CALLS_PER_RUN jobs per run, chosen by a free keyword prescore.
"""

import json
import logging
import sqlite3
from collections import Counter
from datetime import datetime, timezone

import requests
from pydantic import ValidationError

from config import MAX_LLM_CALLS_PER_RUN
from enrich.llm_extract import RateLimitedError, extract_insights, html_to_text
from enrich.scoring import prescore, score_job

logger = logging.getLogger(__name__)

# Silver jobs that are not in Gold yet.
CANDIDATES_SQL = """
    SELECT s.job_id, s.title, s.company, s.location, s.tags, s.description
    FROM silver_jobs AS s
    LEFT JOIN gold_jobs AS g ON g.job_id = s.job_id
    WHERE g.job_id IS NULL
"""

INSERT_SQL = """
    INSERT OR IGNORE INTO gold_jobs (
        job_id, skills, seniority, pakistan_eligible, summary,
        matched_skills, match_score, model, enriched_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def pick_candidates(conn: sqlite3.Connection, limit: int) -> list[tuple]:
    rows = conn.execute(CANDIDATES_SQL).fetchall()
    ranked = sorted(
        rows,
        key=lambda r: prescore(r[1], json.loads(r[4] or "[]"), html_to_text(r[5] or "")),
        reverse=True,
    )
    return ranked[:limit]


def load_gold(conn: sqlite3.Connection, max_calls: int = MAX_LLM_CALLS_PER_RUN) -> Counter:
    stats = Counter()
    candidates = pick_candidates(conn, max_calls)
    stats["waiting"] = len(conn.execute(CANDIDATES_SQL).fetchall()) - len(candidates)

    for job_id, title, company, location, tags_json, description in candidates:
        try:
            insights, model = extract_insights(
                title, company, location, json.loads(tags_json or "[]"), description or "")
        except RateLimitedError:
            logger.warning("LLM rate limit reached; stopping Gold for this run")
            stats["rate_limited"] += 1
            break
        except (requests.RequestException, ValueError, ValidationError, KeyError) as error:
            # One bad answer must not stop the others. The job stays out of Gold,
            # so it is tried again on the next run.
            logger.warning("%s: LLM enrichment failed: %r", job_id, error)
            stats["failed"] += 1
            continue

        score, matched = score_job(insights)
        with conn:  # save each job at once: LLM calls are slow and limited
            conn.execute(INSERT_SQL, (
                job_id,
                json.dumps(insights.skills),
                insights.seniority,
                insights.pakistan_eligible,
                insights.summary,
                json.dumps(matched),
                score,
                model,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ))
        stats["enriched"] += 1
        logger.info("%s: score %d (%s, eligible=%s) %s",
                    job_id, score, insights.seniority, insights.pakistan_eligible, title)

    return stats
