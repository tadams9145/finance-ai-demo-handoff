CREATE TABLE IF NOT EXISTS intents (
    request_key TEXT PRIMARY KEY,
    release_id TEXT NOT NULL,
    release_digest TEXT NOT NULL,
    inputs TEXT NOT NULL,
    run_id TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS effects (
    run_id TEXT PRIMARY KEY REFERENCES intents(run_id),
    fields TEXT NOT NULL
);
