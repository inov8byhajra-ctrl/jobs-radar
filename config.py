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
