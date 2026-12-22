-- Keep all results outside the fixture and play database.
CREATE TABLE snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    mode TEXT NOT NULL CHECK (mode = 'retrospective'),
    evidence TEXT NOT NULL CHECK (evidence = 'revised_only')
);
CREATE TABLE results (
    game_id TEXT PRIMARY KEY NOT NULL,
    home_score INTEGER NOT NULL CHECK (home_score >= 0),
    away_score INTEGER NOT NULL CHECK (away_score >= 0)
);
