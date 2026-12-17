"""Small builders shared by the tests."""

from transform.normalize import Job


def make_job(**overrides) -> Job:
    fields = {
        "source": "remotive",
        "source_job_id": "1",
        "title": "Data Engineer",
        "company": "Acme",
        "url": "https://example.com/job/1",
        "tags": ["python"],
    }
    fields.update(overrides)
    return Job(**fields)
