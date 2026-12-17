"""Settings you are likely to tweak. Kept in one place so no code change is needed."""

# A job counts as "data related" if one of these appears as a whole word
# in its title or its tags (case is ignored).
DATA_KEYWORDS = [
    "data",
    "etl",
    "elt",
    "sql",
    "analytics",
    "bi",
    "dbt",
    "airflow",
    "spark",
    "warehouse",
    "pipeline",
    "python",
]

# A posted date this far in the future is treated as bad data.
# (A little slack covers time-zone differences between sources.)
MAX_FUTURE_DAYS = 1

# Raw Bronze rows are deleted after this many days (only once Silver has
# processed them). Raw JSON is ~7 MB per run, and the database travels between
# GitHub Actions runs, so it must stay small.
BRONZE_RETENTION_DAYS = 3

# ---- Gold / LLM settings ----

# My skills, lower case. Edit this list as you learn new things.
MY_SKILLS = [
    "python",
    "sql",
    "postgresql",
    "etl",
    "pandas",
    "fastapi",
    "git",
    "data analysis",
    "data modeling",
    "excel",
]

# Free tiers are small (OpenRouter ~50 requests/day, Groq ~100/day per model),
# so each run sends at most this many jobs to the LLM.
MAX_LLM_CALLS_PER_RUN = 10

# Both providers speak the same OpenAI-style chat API, so only these differ.
# Pick one with LLM_PROVIDER in .env; LLM_MODEL in .env overrides the default model.
LLM_PROVIDERS = {
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "default_model": "openai/gpt-oss-20b",
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "key_env": "OPENROUTER_API_KEY",
        "default_model": "openrouter/free",
    },
}
DEFAULT_LLM_PROVIDER = "groq"

# Long descriptions cost more tokens; we only send the first part.
MAX_DESCRIPTION_CHARS = 3000

# ---- Delivery (email via Gmail) ----

TOP_N_TO_SEND = 5          # jobs per daily email
MIN_SCORE_TO_SEND = 30     # weaker matches are never sent
SEND_EMPTY_DIGEST = True   # still send "no new matches" so I know the run happened
