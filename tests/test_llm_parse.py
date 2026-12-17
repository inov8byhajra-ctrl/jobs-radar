"""The LLM answer must be turned into JobInsights, or rejected loudly."""

import pytest
from pydantic import ValidationError

from enrich.llm_extract import html_to_text, parse_llm_json

GOOD = '{"skills": [" Python ", "SQL"], "seniority": "mid", "pakistan_eligible": "yes", "summary": "ok"}'


def test_plain_json_is_parsed_and_skills_cleaned():
    result = parse_llm_json(GOOD)
    assert result.skills == ["python", "sql"]
    assert result.seniority == "mid"


def test_json_inside_code_fences_and_chatter_is_found():
    result = parse_llm_json(f"Sure! Here it is:\n```json\n{GOOD}\n```\nHope this helps")
    assert result.pakistan_eligible == "yes"


def test_answer_without_json_is_rejected():
    with pytest.raises(ValueError):
        parse_llm_json("Sorry, I cannot help with that.")


def test_value_outside_allowed_list_is_rejected():
    with pytest.raises(ValidationError):
        parse_llm_json(GOOD.replace('"mid"', '"boss"'))


def test_html_is_stripped_before_sending_to_llm():
    assert html_to_text("<p>Hello&nbsp;<b>world</b></p>\n\n<br>") == "Hello world"
