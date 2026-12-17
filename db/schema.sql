-- BRONZE: raw data exactly as each API sent it.
-- One row = one job from one source on one run. Duplicates are allowed here;
-- we remove them later in the Silver layer.
CREATE TABLE IF NOT EXISTS bronze_jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,   -- 'remotive', 'remoteok' or 'arbeitnow'
    raw_json    TEXT NOT NULL,   -- the whole job dict, stored as JSON text
    fetched_at  TEXT NOT NULL    -- UTC time of the run, ISO format
);
