"""Peek inside gold_jobs: the best matches first."""

from db.database import get_connection

TOP_MATCHES_SQL = """
    SELECT g.match_score, s.title, s.company, g.seniority, g.pakistan_eligible,
           g.matched_skills, g.summary, s.url
    FROM gold_jobs AS g
    JOIN silver_jobs AS s ON s.job_id = g.job_id
    ORDER BY g.match_score DESC
    LIMIT 10
"""

if __name__ == "__main__":
    conn = get_connection()
    total = conn.execute("SELECT COUNT(*) FROM gold_jobs").fetchone()[0]
    print(f"{total} jobs in gold\n")
    for score, title, company, seniority, eligible, matched, summary, url in conn.execute(TOP_MATCHES_SQL):
        print(f"[{score:>3}] {title} @ {company}")
        print(f"      {seniority}, pakistan_eligible={eligible}, my skills: {matched}")
        print(f"      {summary}")
        print(f"      {url}\n")
    conn.close()
