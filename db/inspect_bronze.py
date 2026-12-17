"""Peek inside bronze_jobs with a few SQL queries."""

from db.database import get_connection

QUERIES = {
    "Rows per source": """
        SELECT source, COUNT(*) AS jobs
        FROM bronze_jobs
        GROUP BY source
    """,
    "Batches (one per source per run)": """
        SELECT fetched_at, COUNT(*) AS jobs
        FROM bronze_jobs
        GROUP BY fetched_at
        ORDER BY fetched_at
    """,
    "5 latest titles (read from inside the JSON)": """
        SELECT source,
               COALESCE(json_extract(raw_json, '$.title'),
                        json_extract(raw_json, '$.position')) AS title
        FROM bronze_jobs
        ORDER BY id DESC
        LIMIT 5
    """,
}


if __name__ == "__main__":
    conn = get_connection()
    for heading, sql in QUERIES.items():
        print(f"\n== {heading} ==")
        for row in conn.execute(sql):
            print(row)
    conn.close()
