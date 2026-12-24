# Remote Data Jobs Radar

[![daily-jobs-radar](https://github.com/inov8byhajra-ctrl/jobs-radar/actions/workflows/daily.yml/badge.svg)](https://github.com/inov8byhajra-ctrl/jobs-radar/actions/workflows/daily.yml)
[![tests](https://github.com/inov8byhajra-ctrl/jobs-radar/actions/workflows/tests.yml/badge.svg)](https://github.com/inov8byhajra-ctrl/jobs-radar/actions/workflows/tests.yml)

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

Every day, automatically:
1. Fetch new remote jobs from free APIs
2. Keep only data-related roles (Python, SQL, ETL, data engineering)
3. Remove duplicates across boards
4. Use an LLM to extract skills, seniority and location eligibility
5. Score each job against my skills (0–100)
6. Email the top 5 to me

---

## 🏗️ Architecture (Medallion: Bronze → Silver → Gold)

```mermaid
flowchart TD
    A[Remotive API] --> I
    B[RemoteOK API] --> I
    C[Arbeitnow API<br/>paginated] --> I
    I[Ingestion<br/>timeouts, one source failing never stops the run] --> BR[(BRONZE<br/>raw JSON as received<br/>kept 3 days)]
    BR --> T[Normalize with pydantic<br/>quality checks, keyword filter]
    T --> D{dedup_key<br/>seen before?}
    D -- no --> SI[(SILVER<br/>one schema, unique jobs)]
    D -- yes --> X[skip: INSERT OR IGNORE]
    SI --> P[Free prescore<br/>top 10 only]
    P --> L[LLM via Groq<br/>JSON schema + pydantic,<br/>retry on 429]
    L --> G[(GOLD<br/>skills, seniority, eligibility,<br/>0-100 match score)]
    G --> E[Daily email<br/>top 5 unsent jobs]
    E --> S[mark sent_at]
```

**Runs once a day on GitHub Actions.** The cron is set for 08:17 Pakistan time, but GitHub starts scheduled runs late when it is busy: in the first week they started between 14:20 and 15:50. The runner forgets everything after each run, so the SQLite database is gzipped and kept as the single commit of a `data` branch: restored at the start of a run, force-pushed back at the end.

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

- **Python 3.11+** — `requests`, `pydantic`, `python-dotenv` (plus the standard library: `sqlite3`, `smtplib`, `logging`)
- **Storage** — SQLite (v1), free Postgres e.g. Supabase/Neon (v2)
- **LLM** — Groq free tier (default) or OpenRouter free models, switched with `LLM_PROVIDER` in `.env` — keep LLM calls to filtered top jobs only
- **Delivery** — email via Gmail SMTP (Telegram is blocked in Pakistan)
- **Scheduler** — GitHub Actions cron
- **Tests** — `pytest`

---

## 📁 Folder structure

```
jobs-radar/
├── ingest/               # E: one file per API, each returns raw dicts or raises
│   ├── remotive.py
│   ├── remoteok.py
│   └── arbeitnow.py      # pagination + partial success
├── transform/            # Bronze -> Silver
│   ├── normalize.py      # map each source -> one pydantic Job
│   ├── filters.py        # remote + data-related keywords
│   ├── dedupe.py         # cross-source duplicate key
│   ├── quality.py        # empty title, bad URL, future date
│   └── load_silver.py    # watermark (incremental) + INSERT OR IGNORE (idempotent)
├── enrich/               # Silver -> Gold
│   ├── llm_extract.py    # Groq/OpenRouter, JSON schema, retry with backoff
│   ├── scoring.py        # 0-100 match score in plain Python
│   └── load_gold.py      # cost control: top N per run
├── deliver/
│   └── email_digest.py   # Gmail SMTP, then mark sent_at
├── db/
│   ├── schema.sql        # bronze_jobs, silver_jobs, gold_jobs, pipeline_state
│   ├── database.py       # connect, save Bronze, retention
│   └── inspect_*.py      # quick SQL peeks at each layer
├── docs/                 # README screenshots
├── tests/                # pytest, no network needed
├── config.py             # my skills, keywords, limits
├── main.py               # orchestrator: logging, per-source isolation, exit code
└── .github/workflows/
    ├── daily.yml         # the scheduled pipeline
    └── tests.yml         # runs pytest on every push
```

---

## 🗂️ Data model

**bronze_jobs** — raw data
`id, source, raw_json, fetched_at`

**silver_jobs** — unified + deduped
`job_id (PK), source, title, company, location, tags, salary_min, salary_max, posted_at, url, description, dedup_key (UNIQUE), first_seen_at`

- `dedup_key = sha256(lower(company) + "|" + lower(title))`
- Inserts use `INSERT OR IGNORE` → pipeline is **idempotent** (safe to rerun)

**gold_jobs** — enriched
`job_id (FK), skills, seniority, pakistan_eligible, summary, matched_skills, match_score, model, enriched_at, sent_at`

**pipeline_state** — key/value; holds the Silver watermark (last Bronze id processed)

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
- [x] Send only top filtered jobs to a free LLM (Groq by default, OpenRouter optional)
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
- [x] `pytest` tests for normalize, dedupe, scoring (plus quality, filters, LLM parsing, idempotency, retention, sent-state)
- [x] Architecture diagram in README
- [x] Screenshots in README (email digest + green Actions run)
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
python -m db.inspect_gold      # best matches so far
```

## 🧪 Tests

```bash
python -m pytest -v
```

The tests need no internet and no keys: APIs, the LLM and Gmail are replaced with fakes, and the database is an in-memory SQLite. They cover normalization of all three sources, dedup, filters, quality checks, LLM answer parsing, the scoring rules, idempotent re-runs, Bronze retention, "never email a job twice" and "a failed email fails the run".

---

## 📸 Screenshots

| Daily email | Green GitHub Actions run |
|---|---|
| ![email](docs/email.png) | ![actions](docs/actions.png) |

---

## 📚 What I learned / known limitations

- **LLMs are not deterministic.** The same job got `pakistan_eligible: yes` on my laptop and `no` in CI. Scoring is done in plain Python so it is at least repeatable; a v2 idea is to store the LLM's reason and add a rule-based check for words like "worldwide".
- **The keyword filter is loose on purpose** (high recall). The LLM + score handle precision, and only the top 10 jobs per run reach the LLM to stay inside free limits.
- **Raw Bronze data is kept only 3 days** so the database stays small enough to travel between CI runs (~9 MB gzipped with one run per day). Long-term raw storage would need object storage or Postgres.
- **A changed API must fail loudly.** Each source checks the response shape and raises, instead of quietly returning 0 jobs.
- **A green run is not proof that it worked.** From 19 to 24 December 2026 no email arrived, yet every run was green. Changing my Google password had cancelled the Gmail App Password, and the pipeline only logged the error. Now a failed email makes the run exit with code 1, so GitHub marks it red. No jobs were lost, because `sent_at` is only filled after a successful send.
- **Find the real error before fixing it.** The log said "Connection unexpectedly closed", which looks like a network problem. `smtplib` had retried the rejected login with a second method, and Gmail hung up. Logging in with one method showed the real answer: `535 Username and Password not accepted`.

## 🙏 Data credits

Job data comes from the public APIs of [Remotive](https://remotive.com), [RemoteOK](https://remoteok.com) and [Arbeitnow](https://www.arbeitnow.com). Every job in the email links back to its original posting.

---

## 📈 Progress

- [x] Milestone 0 — Setup
- [x] Milestone 1 — Ingestion
- [x] Milestone 2 — Transform
- [x] Milestone 3 — Orchestration v1
- [x] Milestone 4 — AI Enrichment
- [x] Milestone 5 — Delivery
- [x] Milestone 6 — Automation
- [x] Milestone 7 — Polish
