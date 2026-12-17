-- BRONZE: raw data exactly as each API sent it.
-- One row = one job from one source on one run. Duplicates are allowed here;
-- we remove them later in the Silver layer.
CREATE TABLE IF NOT EXISTS bronze_jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,   -- 'remotive', 'remoteok' or 'arbeitnow'
    raw_json    TEXT NOT NULL,   -- the whole job dict, stored as JSON text
    fetched_at  TEXT NOT NULL    -- UTC time of the run, ISO format
);

-- SILVER: one clean, unified schema for every source, one row per unique job.
CREATE TABLE IF NOT EXISTS silver_jobs (
    job_id         TEXT PRIMARY KEY,      -- '<source>:<id in that source>'
    source         TEXT NOT NULL,
    title          TEXT NOT NULL,
    company        TEXT NOT NULL,
    location       TEXT,
    tags           TEXT,                  -- JSON list, e.g. '["python", "sql"]'
    salary_min     INTEGER,
    salary_max     INTEGER,
    posted_at      TEXT,                  -- UTC, ISO format
    url            TEXT NOT NULL,
    description    TEXT,                  -- kept for the LLM step (Milestone 4)
    dedup_key      TEXT NOT NULL UNIQUE,  -- same company + title = same job
    first_seen_at  TEXT NOT NULL
);

-- Small key/value table that remembers where the last run stopped.
CREATE TABLE IF NOT EXISTS pipeline_state (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
