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
CREATE TABLE IF NOT EXISTS event_checkpoints (
    consumer TEXT NOT NULL,
    run_id TEXT NOT NULL REFERENCES intents(run_id),
    cursor TEXT,
    sequence INTEGER,
    reconciled_status TEXT,
    PRIMARY KEY (consumer, run_id)
);
CREATE TABLE IF NOT EXISTS event_effects (
    consumer TEXT NOT NULL,
    run_id TEXT NOT NULL REFERENCES intents(run_id),
    event_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (consumer, run_id, event_id),
    UNIQUE (consumer, run_id, sequence)
);
