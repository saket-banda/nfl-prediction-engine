-- One immutable development snapshot per file. Outcomes live in another file.
CREATE TABLE snapshot (
    id TEXT PRIMARY KEY NOT NULL,
    mode TEXT NOT NULL CHECK (mode = 'retrospective'),
    evidence TEXT NOT NULL CHECK (evidence = 'revised_only')
);

CREATE TABLE games (
    game_id TEXT PRIMARY KEY NOT NULL,
    season INTEGER NOT NULL CHECK (season BETWEEN 2010 AND 2023),
    week INTEGER NOT NULL CHECK (week BETWEEN 1 AND 18),
    kickoff_utc TEXT NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_franchise TEXT NOT NULL,
    away_franchise TEXT NOT NULL,
    location TEXT NOT NULL CHECK (location IN ('Home','Neutral')),
    CHECK (home_franchise <> away_franchise)
);
CREATE INDEX games_by_week ON games(season, week, kickoff_utc);

CREATE TABLE events (
    game_id TEXT NOT NULL REFERENCES games(game_id),
    play_id INTEGER NOT NULL CHECK (play_id > 0),
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    posteam TEXT,
    defteam TEXT,
    offense_franchise TEXT,
    defense_franchise TEXT,
    play_type TEXT,
    play_type_nfl TEXT,
    down INTEGER,
    yards_gained REAL,
    qb_spike INTEGER,
    qb_kneel INTEGER,
    two_point_attempt INTEGER,
    sack INTEGER,
    qb_scramble INTEGER,
    play_deleted INTEGER,
    qb_dropback INTEGER,
    pass_attempt INTEGER,
    rush_attempt INTEGER,
    pass_scramble_overlap INTEGER NOT NULL CHECK (pass_scramble_overlap IN (0, 1)),
    disposition TEXT NOT NULL CHECK (disposition <> 'review'),
    play_family TEXT CHECK (play_family IN ('pass','run')),
    PRIMARY KEY (game_id, play_id),
    CHECK (play_family IS NULL OR (
        down IS NOT NULL AND down BETWEEN 1 AND 4 AND yards_gained IS NOT NULL
        AND offense_franchise IS NOT NULL AND defense_franchise IS NOT NULL
        AND offense_franchise <> defense_franchise
    ))
) WITHOUT ROWID;

-- kickoff_utc is stored as canonical UTC to make ordering unambiguous.
CREATE VIEW weeks AS
SELECT season, week, MIN(kickoff_utc) AS opener_utc,
       strftime('%Y-%m-%dT%H:%M:%SZ', MIN(kickoff_utc), '-24 hours') AS cutoff_utc,
       COUNT(*) AS games
FROM games GROUP BY season, week;

CREATE VIEW targets AS
SELECT w.cutoff_utc, g.* FROM weeks w
JOIN games g USING (season, week);

-- Only earlier regular-season weeks may enter the retrospective history.
-- No claim about public availability or exact completion follows from kickoff.
CREATE VIEW prior_games AS
SELECT w.season AS forecast_season, w.week AS forecast_week, w.cutoff_utc, g.*
FROM weeks w JOIN games g
    ON (g.season, g.week) < (w.season, w.week)
    AND g.kickoff_utc < w.cutoff_utc;

CREATE VIEW prior_plays AS
SELECT h.forecast_season, h.forecast_week, h.cutoff_utc,
       h.season AS source_season, h.week AS source_week,
       p.game_id, p.play_id, p.offense_franchise, p.defense_franchise,
       p.disposition, p.play_family, p.down, p.yards_gained
FROM prior_games h JOIN events p USING (game_id)
WHERE p.play_family IS NOT NULL;
