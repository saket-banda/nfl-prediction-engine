-- Connection-local views over a verified, read-only retrospective snapshot.
-- Both policies use the same targets. The lag applies to the source week.
CREATE TEMP VIEW timing_rules(policy, extra_weeks) AS
VALUES ('primary', 0), ('sensitivity', 1);

CREATE TEMP VIEW timing_targets AS
SELECT r.policy, t.* FROM main.targets t CROSS JOIN timing_rules r;

CREATE TEMP VIEW timing_history AS
SELECT r.policy, h.forecast_season, h.forecast_week, h.cutoff_utc,
       h.season AS source_season, h.week AS source_week, h.game_id,
       (h.season > 2010) AS fitting_candidate
FROM main.prior_games h CROSS JOIN timing_rules r
WHERE h.season < h.forecast_season
   OR (h.season = h.forecast_season AND h.week < h.forecast_week - r.extra_weeks);

-- These are keys only. 2010 can supply history but cannot supply fitting labels.
CREATE TEMP VIEW timing_result_keys AS
SELECT policy, forecast_season, forecast_week, cutoff_utc, game_id,
       source_season, source_week
FROM timing_history WHERE fitting_candidate = 1;

CREATE TEMP VIEW timing_play_keys AS
SELECT h.policy, h.forecast_season, h.forecast_week, h.cutoff_utc,
       h.source_season, h.source_week, h.game_id, e.play_id
FROM timing_history h JOIN main.events e USING (game_id)
WHERE e.play_family IS NOT NULL;
