"""Fetch remote jobs from the RemoteOK public API.

Source: https://remoteok.com (credit the source and link back to each job).
"""

import requests

REMOTEOK_URL = "https://remoteok.com/api"
TIMEOUT_SECONDS = 30
HEADERS = {"User-Agent": "jobs-radar/0.1 (learning project)"}


def fetch_remoteok_jobs() -> list[dict]:
    """Return the raw job dicts from RemoteOK. Raises if the call fails."""
    response = requests.get(REMOTEOK_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()

    data = response.json()
    if not isinstance(data, list):
        raise ValueError(f"expected a list from RemoteOK, got {type(data).__name__}")

    # Item 0 is a legal/metadata notice, not a job.
    return data[1:]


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
