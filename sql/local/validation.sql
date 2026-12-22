-- The validation ledger never accepts retrospective records or labels.
CREATE TABLE IF NOT EXISTS play_versions (
    season INTEGER NOT NULL CHECK (season BETWEEN 2010 AND 2023),
    version_ref TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    evidence TEXT NOT NULL CHECK (evidence IN ('archive','capture')),
    published_at TEXT,
    captured_at TEXT NOT NULL,
    completed_by TEXT NOT NULL,
    stored_at TEXT NOT NULL,
    game_ids TEXT NOT NULL,
    payload BLOB NOT NULL,
    finals_json TEXT CHECK (finals_json IS NULL OR
        (evidence='archive' AND published_at IS NOT NULL AND completed_by=published_at)),
    last_event_at TEXT GENERATED ALWAYS AS
        (CASE WHEN finals_json IS NULL THEN completed_by END) VIRTUAL,
    PRIMARY KEY (season, version_ref)
);

-- One request per mode and week. The request contains the schedule identity,
-- UTC availability, target kickoffs and exact required prior game keys.
CREATE TABLE IF NOT EXISTS batches (
    mode TEXT NOT NULL CHECK (mode IN ('live','replay')),
    season INTEGER NOT NULL CHECK (season BETWEEN 2010 AND 2023),
    week INTEGER NOT NULL CHECK (week BETWEEN 1 AND 18),
    cutoff_utc TEXT NOT NULL,
    request TEXT NOT NULL,
    frozen_at TEXT NOT NULL,
    PRIMARY KEY (mode, season, week)
);

CREATE TABLE IF NOT EXISTS selected (
    mode TEXT NOT NULL,
    season INTEGER NOT NULL,
    week INTEGER NOT NULL,
    source_season INTEGER NOT NULL,
    version_ref TEXT NOT NULL,
    PRIMARY KEY (mode, season, week, source_season),
    FOREIGN KEY (mode, season, week) REFERENCES batches(mode, season, week),
    FOREIGN KEY (source_season, version_ref) REFERENCES play_versions(season, version_ref)
);

-- Diagnostic evidence only. No path joins these rows to a selected version.
CREATE TABLE IF NOT EXISTS blocked_pilots (
    audit_id TEXT PRIMARY KEY NOT NULL,
    checked_at TEXT NOT NULL,
    report TEXT NOT NULL
);
