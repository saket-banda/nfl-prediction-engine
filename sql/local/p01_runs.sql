CREATE TABLE IF NOT EXISTS p01_runs (
    run_id TEXT PRIMARY KEY NOT NULL,
    started_at_utc TEXT NOT NULL,
    metadata_json TEXT NOT NULL CHECK (json_valid(metadata_json))
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS p01_records (
    run_id TEXT NOT NULL REFERENCES p01_runs(run_id),
    kind TEXT NOT NULL CHECK (kind IN ('fold', 'inner_predictions', 'selection', 'outer_predictions')),
    policy TEXT NOT NULL CHECK (policy IN ('primary', 'sensitivity')),
    season INTEGER NOT NULL CHECK (season BETWEEN 2014 AND 2023),
    week INTEGER NOT NULL CHECK (week BETWEEN 0 AND 18),
    candidate TEXT NOT NULL,
    c REAL NOT NULL,
    recorded_at_utc TEXT NOT NULL,
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    PRIMARY KEY (run_id, kind, policy, season, week, candidate, c),
    CHECK ((kind IN ('fold', 'outer_predictions')) = (week > 0)),
    CHECK (kind = 'fold' OR season >= 2017),
    CHECK (
        (kind = 'inner_predictions' AND candidate <> '' AND c IN (0.01, 0.1, 1.0))
        OR (kind <> 'inner_predictions' AND candidate = '' AND c = 0)
    )
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS p01_failures (
    id INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES p01_runs(run_id),
    operation TEXT NOT NULL CHECK (operation IN ('selection', 'outer_predictions')),
    policy TEXT NOT NULL,
    season INTEGER NOT NULL,
    week INTEGER NOT NULL,
    recorded_at_utc TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL
);
