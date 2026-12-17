# Remote Data Jobs Radar

A daily data pipeline that collects remote data engineering jobs from free public APIs, cleans and deduplicates them, enriches them with an LLM, scores them against my skills, and emails me the top matches.

Built as a learning + portfolio project. **Learning the code is as important as finishing it.**

---

## 🧑‍🏫 Instructions for Claude Code (read first)

I am a final-year CS student learning data engineering. Work in **teaching mode**:

1. **One small step at a time.** Never build the whole project in one go. Finish one milestone task, then stop.
2. **Explain before you code.** Before writing a file, explain in 3–5 simple lines (simple English or Roman Urdu) *what* we are building and *why*.
3. **Explain after you code.** After writing, explain the key lines: libraries used, important functions, and any data engineering concept (ETL, idempotency, dedup, etc.).
4. **Let me run it.** Give me the exact command to run and what output I should expect. Wait for me to confirm before moving on.
5. **Keep code simple and readable.** Clear names, small functions, comments only where logic is not obvious. No over-engineering.
6. **Ask me a quick check question** at the end of each milestone (1–2 questions) to make sure I understood.
7. **Show errors as lessons.** If something fails, explain why it failed and how to debug it.
8. **Never hardcode secrets.** Use `.env` locally and GitHub Secrets in CI.
9. Update the **Progress** checklist at the bottom of this README as we finish tasks.

---

## 🎯 Problem

Remote jobs are spread across many boards, many are duplicates, and it is hard to know which ones fit my skills and are open to candidates from Pakistan. Checking manually wastes hours every day.

## ✅ Goal

Every morning, automatically:
1. Fetch new remote jobs from free APIs
2. Keep only data-related roles (Python, SQL, ETL, data engineering)
3. Remove duplicates across boards
4. Use an LLM to extract skills, seniority and location eligibility
5. Score each job against my skills (0–100)
6. Email the top 5 to me

---

## 🏗️ Architecture (Medallion: Bronze → Silver → Gold)

```
[Remotive] [RemoteOK] [Arbeitnow]
        │
        ▼
   Ingestion  ───────────►  BRONZE  (raw JSON, as received)
        │
        ▼
 Normalize + Clean + Dedup ►  SILVER  (one unified schema, unique jobs)
        │
        ▼
 LLM Enrich + Score ──────►  GOLD    (skills, seniority, eligibility, match score)
        │
        ▼
 Daily email digest  (+ weekly skills-trend report in v2)

 Scheduler: GitHub Actions cron (daily)
```

---

## 🔌 Data sources (free, no key)

| Source | Endpoint | Notes |
|---|---|---|
| Remotive | `https://remotive.com/api/remote-jobs?search=data` | Feed is delayed ~24h per their terms. Credit the source. |
| RemoteOK | `https://remoteok.com/api` | First element of the array is metadata, skip it. Set a `User-Agent` header. Credit the source. |
| Arbeitnow | `https://www.arbeitnow.com/api/job-board-api` | Paginated. Filter `remote == true`. |

Rules: respect rate limits, add timeouts, always store and show the original job URL (attribution).

---

## 🧱 Tech stack (all free)

- **Python 3.11+** — `requests`, `pandas`, `pydantic`, `python-dotenv`
- **Storage** — SQLite (v1), free Postgres e.g. Supabase/Neon (v2)
- **LLM** — Groq free tier (default) or OpenRouter free models, switched with `LLM_PROVIDER` in `.env` — keep LLM calls to filtered top jobs only
- **Delivery** — email via Gmail SMTP (Telegram is blocked in Pakistan)
- **Scheduler** — GitHub Actions cron
- **Tests** — `pytest`

---

## 📁 Folder structure

```
jobs-radar/
├── ingest/
│   ├── remotive.py
│   ├── remoteok.py
│   └── arbeitnow.py
├── transform/
│   ├── normalize.py      # map each source -> unified schema
│   ├── filters.py        # keep data-related jobs
│   ├── dedupe.py         # cross-source duplicate removal
│   └── quality.py        # data quality checks
├── enrich/
│   ├── llm_extract.py    # LLM -> structured JSON
│   └── scoring.py        # match score vs my skills
├── deliver/
│   └── email_digest.py
├── db/
│   ├── schema.sql
│   └── database.py
├── tests/
├── config.py             # my skills, keywords, settings
├── main.py               # runs the full pipeline
├── requirements.txt
├── .env.example
└── .github/workflows/daily.yml
```

---

## 🗂️ Data model

**bronze_jobs** — raw data
`id, source, raw_json, fetched_at`

**silver_jobs** — unified + deduped
`job_id (PK), source, title, company, location, tags, salary_min, salary_max, posted_at, url, dedup_key (UNIQUE), first_seen_at`

- `dedup_key = sha256(lower(company) + "|" + lower(title))`
- Inserts use `INSERT OR IGNORE` → pipeline is **idempotent** (safe to rerun)

**gold_jobs** — enriched
`job_id (FK), skills, seniority, pakistan_eligible, summary, match_score, sent_at`

---

## 🧭 Milestones (build in this order)

### Milestone 0 — Setup
- [x] Create folders, virtual env, `requirements.txt`, `.env.example`, `.gitignore`
- **Learn:** virtual environments, why secrets never go in git

### Milestone 1 — Ingestion (Bronze)
- [x] Fetch from Remotive with `requests` (timeout + error handling)
- [x] Add RemoteOK and Arbeitnow
- [x] Save raw JSON to `bronze_jobs`
- **Learn:** REST APIs, JSON, HTTP status codes, why we keep raw data

### Milestone 2 — Transform (Silver)
- [x] Normalize each source into one `pydantic` model
- [x] Filter data-related jobs using keywords in `config.py`
- [x] Dedup with `dedup_key`, incremental insert
- [x] Data quality checks (empty title, bad URL, future date)
- **Learn:** schema normalization, deduplication, idempotency, incremental loads, data quality

### Milestone 3 — Orchestration v1
- [x] `main.py` runs ingest → transform in order
- [x] Logging: fetched / new / duplicates / failed per source
- [x] One failing source must not break the whole run
- **Learn:** pipeline orchestration, logging, fault tolerance

### Milestone 4 — AI Enrichment (Gold)
- [x] Send only top filtered jobs to OpenRouter free model
- [x] Force structured JSON output and validate it with `pydantic`
- [x] Retry with backoff on rate limits (429)
- [x] Match score vs my skills
- **Learn:** LLMs inside pipelines, structured output, rate limits, cost control

### Milestone 5 — Delivery
- [x] Daily email with the top 5 unsent jobs (title, company, score, summary, link)
- [x] Mark them as sent
- **Learn:** SMTP email, secrets for login, state tracking, at-least-once delivery

### Milestone 6 — Automation
- [x] GitHub Actions workflow runs daily (cron)
- [x] Secrets in GitHub Secrets
- [x] Persist the SQLite DB between runs (gzipped DB on a force-pushed `data` branch, 3-day Bronze retention)
- **Learn:** CI/CD, cron, stateful pipelines in stateless runners

### Milestone 7 — Polish
- [ ] `pytest` tests for normalize, dedupe, scoring
- [ ] Architecture diagram + screenshots in README
- **Learn:** testing data pipelines, documentation

---

## 🚀 v2 ideas (after v1 works)

- Weekly **skills-trend report** ("most demanded skill this week")
- **dbt** for Silver → Gold models
- **Prefect / Airflow** orchestration
- **Streamlit** dashboard
- Postgres on Supabase/Neon

---

## 🔐 Environment variables (`.env.example`)

```
LLM_PROVIDER=groq        # groq or openrouter
LLM_MODEL=               # optional; default per provider is in config.py
GROQ_API_KEY=
OPENROUTER_API_KEY=
EMAIL_ADDRESS=
EMAIL_APP_PASSWORD=     # Gmail App Password
EMAIL_TO=               # optional
```

---

## ▶️ Run locally

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # fill in keys
python main.py
```

---

## 📈 Progress

- [x] Milestone 0 — Setup
- [x] Milestone 1 — Ingestion
- [x] Milestone 2 — Transform
- [x] Milestone 3 — Orchestration v1
- [x] Milestone 4 — AI Enrichment
- [x] Milestone 5 — Delivery
- [x] Milestone 6 — Automation
- [ ] Milestone 7 — Polish
