"""Ask an LLM (Groq or OpenRouter) to turn a job description into structured facts."""

import html
import json
import logging
import os
import re
import time
from typing import Literal

import requests
from pydantic import BaseModel, Field, field_validator

from config import DEFAULT_LLM_PROVIDER, LLM_PROVIDERS, MAX_DESCRIPTION_CHARS

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 60       # LLMs are slower than normal APIs
MAX_ATTEMPTS = 4
FIRST_WAIT_SECONDS = 5     # then 10, 20 ... (exponential backoff)
RETRY_STATUSES = {429, 500, 502, 503}


class RateLimitedError(Exception):
    """The LLM API kept answering 429 even after retries (daily limit is likely used up)."""


def get_provider() -> tuple[str, dict, str | None, str]:
    """Return (provider name, its settings, api key or None, model) from .env."""
    name = (os.getenv("LLM_PROVIDER") or DEFAULT_LLM_PROVIDER).strip().lower()
    if name not in LLM_PROVIDERS:
        raise ValueError(f"LLM_PROVIDER={name!r}; use one of {list(LLM_PROVIDERS)}")
    settings = LLM_PROVIDERS[name]
    api_key = os.getenv(settings["key_env"])
    model = os.getenv("LLM_MODEL") or settings["default_model"]
    return name, settings, api_key, model


class JobInsights(BaseModel):
    """The exact shape we want back from the LLM. Anything else is rejected."""
    skills: list[str]
    seniority: Literal["intern", "junior", "mid", "senior", "lead", "unknown"]
    pakistan_eligible: Literal["yes", "no", "unknown"]
    summary: str = Field(max_length=400)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, skills: list[str]) -> list[str]:
        return [s.strip().lower() for s in skills if s and s.strip()][:10]


SYSTEM_PROMPT = (
    "You extract facts from job postings. Answer ONLY with a JSON object, no other text. "
    "skills: up to 10 concrete technical skills, lower case (e.g. python, sql, airflow). "
    "seniority: one of intern, junior, mid, senior, lead, unknown. "
    "pakistan_eligible: 'yes' if someone living in Pakistan can apply "
    "(worldwide, anywhere, Asia, or Pakistan listed), 'no' if the job is limited to "
    "other countries or regions, 'unknown' if the posting does not say. "
    "summary: one or two plain sentences about the role, under 300 characters."
)

# JSON Schema sent with the request so supporting models are forced into this shape.
RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "job_insights",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "skills": {"type": "array", "items": {"type": "string"}},
                "seniority": {"type": "string",
                              "enum": ["intern", "junior", "mid", "senior", "lead", "unknown"]},
                "pakistan_eligible": {"type": "string", "enum": ["yes", "no", "unknown"]},
                "summary": {"type": "string"},
            },
            "required": ["skills", "seniority", "pakistan_eligible", "summary"],
            "additionalProperties": False,
        },
    },
}


def html_to_text(raw_html: str) -> str:
    """Strip HTML tags and extra spaces so we do not pay tokens for markup."""
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def build_user_message(title: str, company: str, location: str | None,
                       tags: list[str], description_html: str) -> str:
    description = html_to_text(description_html)[:MAX_DESCRIPTION_CHARS]
    return (
        f"Title: {title}\n"
        f"Company: {company}\n"
        f"Location: {location or 'not given'}\n"
        f"Tags: {', '.join(tags) or 'none'}\n"
        f"Description: {description}"
    )


def parse_llm_json(content: str) -> JobInsights:
    """Free models sometimes wrap JSON in ``` fences or add words; dig the object out."""
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"no JSON object in LLM answer: {content[:120]!r}")
    data = json.loads(content[start:end + 1])
    return JobInsights.model_validate(data)


def _seconds_to_wait(response, backoff: int) -> int:
    """Use the server's Retry-After header when it sends one, else our own backoff."""
    try:
        return max(backoff, int(float(response.headers.get("retry-after", 0))))
    except ValueError:
        return backoff


def _post_with_retry(url: str, payload: dict, api_key: str) -> dict:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    backoff = FIRST_WAIT_SECONDS

    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT_SECONDS)

        if response.status_code not in RETRY_STATUSES:
            response.raise_for_status()
            return response.json()

        if attempt == MAX_ATTEMPTS:
            break
        wait = _seconds_to_wait(response, backoff)
        logger.warning("LLM API answered %d, retry %d/%d in %ds",
                       response.status_code, attempt, MAX_ATTEMPTS - 1, wait)
        time.sleep(wait)
        backoff *= 2

    if response.status_code == 429:
        raise RateLimitedError("still rate limited after retries")
    response.raise_for_status()
    return response.json()  # not reached; raise_for_status raised for 5xx


def extract_insights(title: str, company: str, location: str | None,
                     tags: list[str], description_html: str) -> tuple[JobInsights, str]:
    """Return (insights, model name). Raises on missing key, HTTP errors or bad JSON."""
    provider, settings, api_key, model = get_provider()
    if not api_key:
        raise RuntimeError(f"{settings['key_env']} is not set in .env ({provider})")

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_message(
                title, company, location, tags, description_html)},
        ],
        "response_format": RESPONSE_FORMAT,
        "temperature": 0,  # same input -> as close to the same answer as possible
    }

    answer = _post_with_retry(settings["url"], payload, api_key)
    content = answer["choices"][0]["message"]["content"] or ""
    return parse_llm_json(content), answer.get("model", model)
