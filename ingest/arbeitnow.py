"""Fetch jobs from the Arbeitnow public API (paginated).

Source: https://www.arbeitnow.com (credit the source and link back to each job).
"""

import logging
import time

import requests

logger = logging.getLogger(__name__)

ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "jobs-radar/0.1 (learning project)"}
MAX_PAGES = 3              # safety limit: never loop forever
SECONDS_BETWEEN_PAGES = 1  # be polite to the free API


def _fetch_page(page: int) -> dict:
    response = requests.get(
        ARBEITNOW_URL,
        params={"page": page},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    data = response.json()
    if not isinstance(data, dict) or "data" not in data:
        raise ValueError("Arbeitnow response has no 'data' key; did the API change?")
    return data


def fetch_arbeitnow_jobs() -> list[dict]:
    """Return raw job dicts from the first few pages of Arbeitnow.

    Page 1 failing raises (nothing to return). A later page failing is logged,
    and the jobs from earlier pages are still returned (partial success).
    """
    all_jobs = []

    for page in range(1, MAX_PAGES + 1):
        try:
            data = _fetch_page(page)
        except (requests.RequestException, ValueError) as error:
            if page == 1:
                raise
            logger.warning("page %d failed, keeping %d jobs from earlier pages: %s",
                           page, len(all_jobs), error)
            break

        jobs_on_page = data.get("data", [])
        logger.info("page %d: %d jobs", page, len(jobs_on_page))
        all_jobs.extend(jobs_on_page)

        has_next_page = data.get("links", {}).get("next")
        if not jobs_on_page or not has_next_page:
            break

        time.sleep(SECONDS_BETWEEN_PAGES)

    return all_jobs


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    jobs = fetch_arbeitnow_jobs()
    remote_jobs = [job for job in jobs if job.get("remote") is True]
    print(f"[arbeitnow] fetched {len(jobs)} jobs, {len(remote_jobs)} are remote")

    if jobs:
        first = jobs[0]
        print("First job:")
        print("  title  :", first.get("title"))
        print("  company:", first.get("company_name"))
        print("  remote :", first.get("remote"))
        print("  url    :", first.get("url"))
        print("  keys   :", list(first.keys()))
