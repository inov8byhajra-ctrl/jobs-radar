"""Fetch remote jobs from the Remotive public API.

Source: https://remotive.com (credit the source; feed is delayed ~24h).
"""

import requests

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "jobs-radar/0.1 (learning project)"}


def fetch_remotive_jobs(search: str = "data") -> list[dict]:
    """Return the raw job dicts from Remotive.

    Raises requests.RequestException if the call fails; the caller (main.py)
    decides what to do about it.
    """
    response = requests.get(
        REMOTIVE_URL,
        params={"search": search},
        headers=HEADERS,
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()  # 4xx / 5xx status -> raises HTTPError

    data = response.json()
    if not isinstance(data, dict) or "jobs" not in data:
        # A changed API must fail loudly, not quietly look like "0 jobs today".
        raise ValueError("Remotive response has no 'jobs' key; did the API change?")
    return data["jobs"]


if __name__ == "__main__":
    jobs = fetch_remotive_jobs()
    print(f"[remotive] fetched {len(jobs)} jobs")

    if jobs:
        first = jobs[0]
        print("First job:")
        print("  title  :", first.get("title"))
        print("  company:", first.get("company_name"))
        print("  url    :", first.get("url"))
        print("  keys   :", list(first.keys()))
