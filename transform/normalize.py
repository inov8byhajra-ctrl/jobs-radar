"""Map each source's raw job dict to one shared Job model (the Silver schema)."""

from datetime import datetime, timezone

from pydantic import BaseModel, field_validator


class Job(BaseModel):
    source: str
    source_job_id: str
    title: str
    company: str
    location: str | None = None
    tags: list[str] = []
    salary_min: int | None = None
    salary_max: int | None = None
    posted_at: datetime | None = None
    url: str
    remote: bool = True
    description: str = ""

    @field_validator("title", "company", "url", "description")
    @classmethod
    def strip_spaces(cls, value: str) -> str:
        return value.strip()

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, tags: list[str]) -> list[str]:
        return [tag.strip().lower() for tag in tags if tag and tag.strip()]

    @field_validator("posted_at")
    @classmethod
    def assume_utc(cls, value: datetime | None) -> datetime | None:
        # Some sources send times without a time zone; we treat them as UTC.
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @property
    def job_id(self) -> str:
        return f"{self.source}:{self.source_job_id}"


def _zero_to_none(value):
    """RemoteOK uses 0 to mean 'salary unknown'."""
    return value or None


def normalize_remotive(raw: dict) -> Job:
    return Job(
        source="remotive",
        source_job_id=str(raw["id"]),
        title=raw["title"],
        company=raw["company_name"],
        location=raw.get("candidate_required_location"),
        tags=raw.get("tags") or [],
        posted_at=raw.get("publication_date"),
        url=raw["url"],
        description=raw.get("description") or "",
        # Remotive salary is free text like '$170k - $200k'; parsing it is a v2 idea.
    )


def normalize_remoteok(raw: dict) -> Job:
    return Job(
        source="remoteok",
        source_job_id=str(raw["id"]),
        title=raw["position"],
        company=raw["company"],
        location=raw.get("location"),
        tags=raw.get("tags") or [],
        salary_min=_zero_to_none(raw.get("salary_min")),
        salary_max=_zero_to_none(raw.get("salary_max")),
        posted_at=raw.get("date"),
        url=raw["url"],
        description=raw.get("description") or "",
    )


def normalize_arbeitnow(raw: dict) -> Job:
    return Job(
        source="arbeitnow",
        source_job_id=raw["slug"],
        title=raw["title"],
        company=raw["company_name"],
        location=raw.get("location"),
        tags=raw.get("tags") or [],
        posted_at=raw.get("created_at"),  # unix seconds; pydantic converts it
        url=raw["url"],
        remote=bool(raw.get("remote")),
        description=raw.get("description") or "",
    )


NORMALIZERS = {
    "remotive": normalize_remotive,
    "remoteok": normalize_remoteok,
    "arbeitnow": normalize_arbeitnow,
}


def normalize(source: str, raw: dict) -> Job:
    """Raises KeyError or pydantic.ValidationError if the raw job is unusable."""
    return NORMALIZERS[source](raw)
