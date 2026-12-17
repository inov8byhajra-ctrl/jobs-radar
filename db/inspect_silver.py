"""Peek inside silver_jobs with a few SQL queries."""

from db.database import get_connection

QUERIES = {
    "Unique jobs per source": """
        SELECT source, COUNT(*) AS jobs
        FROM silver_jobs
        GROUP BY source
    """,
    "Bronze rows vs Silver rows": """
        SELECT (SELECT COUNT(*) FROM bronze_jobs) AS bronze_rows,
               (SELECT COUNT(*) FROM silver_jobs) AS silver_rows
    """,
    "Watermark (last Bronze id processed)": """
        SELECT key, value FROM pipeline_state
    """,
    "Newest jobs": """
        SELECT source, title, company, substr(posted_at, 1, 10) AS posted
        FROM silver_jobs
        ORDER BY posted_at DESC
        LIMIT 10
    """,
}


if __name__ == "__main__":
    conn = get_connection()
    for heading, sql in QUERIES.items():
        print(f"\n== {heading} ==")
        for row in conn.execute(sql):
            print(row)
    conn.close()
