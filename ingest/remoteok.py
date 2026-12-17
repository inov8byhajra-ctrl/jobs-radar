"""Fetch remote jobs from the RemoteOK public API.

Source: https://remoteok.com (credit the source and link back to each job).
"""

import requests

REMOTEOK_URL = "https://remoteok.com/api"
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "jobs-radar/0.1 (learning project)"}


def fetch_remoteok_jobs() -> list[dict]:
    """Return the raw job dicts from RemoteOK, or an empty list if the call fails."""
    try:
        response = requests.get(REMOTEOK_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"[remoteok] request failed: {error}")
        return []

    data = response.json()

    # RemoteOK returns a list. Item 0 is a legal/metadata notice, not a job.
    jobs = data[1:]
    return jobs


if __name__ == "__main__":
    jobs = fetch_remoteok_jobs()
    print(f"[remoteok] fetched {len(jobs)} jobs")

    if jobs:
        first = jobs[0]
        print("First job:")
        print("  title  :", first.get("position"))
        print("  company:", first.get("company"))
        print("  url    :", first.get("url"))
        print("  keys   :", list(first.keys()))
