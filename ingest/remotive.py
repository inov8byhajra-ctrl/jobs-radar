"""Fetch remote jobs from the Remotive public API.

Source: https://remotive.com (credit the source; feed is delayed ~24h).
"""

import requests

REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "jobs-radar/0.1 (learning project)"}


def fetch_remotive_jobs(search: str = "data") -> list[dict]:
    """Return the raw job dicts from Remotive, or an empty list if the call fails."""
    try:
        response = requests.get(
            REMOTIVE_URL,
            params={"search": search},
            headers=HEADERS,
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()  # 4xx / 5xx status -> raises HTTPError
    except requests.RequestException as error:
        print(f"[remotive] request failed: {error}")
        return []

    data = response.json()
    return data.get("jobs", [])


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
