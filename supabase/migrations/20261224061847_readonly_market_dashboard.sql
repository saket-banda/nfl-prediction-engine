create role nfl_dashboard_reader nologin noinherit;
alter role nfl_dashboard_reader set default_transaction_read_only = on;

create view nfl_market.dashboard_odds with (security_barrier = true) as
select p.game_id, p.season, p.week, p.home_team, p.away_team, g.kickoff_at,
       p.cutoff_at, p.study, p.arm, p.model_version, p.generated_at, p.observed_at,
       p.market_ticker, p.yes_bid, p.yes_ask, p.model_probability,
       p.market_probability, p.home_score, p.away_score, p.outcome_revision
from nfl_market.paired_games p
join nfl_market.games g using (game_id, cutoff_at)
where p.season >= 2026 and p.study = 'prospective' and p.arm = 'independent'
  and (p.model_version like 'B-%' or p.model_version like 'dynamic-season-reset-%');

create view nfl_market.dashboard_paper with (security_barrier = true) as
select p.game_id, p.season, p.week, g.home_team, g.away_team, p.cutoff_at,
       p.study, p.model_version, p.strategy_version, p.side, p.decided_at,
       p.price, p.fee, p.size, p.payout, p.settlement_revision, p.net_pnl
from nfl_market.paper_results p
join nfl_market.games g using (game_id, cutoff_at)
where p.season >= 2026 and p.study = 'prospective' and p.arm = 'independent'
  and (p.model_version like 'B-%' or p.model_version like 'dynamic-season-reset-%');

revoke all on nfl_market.dashboard_odds, nfl_market.dashboard_paper
from public, anon, authenticated;
grant usage on schema nfl_market to nfl_dashboard_reader;
grant select on nfl_market.dashboard_odds, nfl_market.dashboard_paper to nfl_dashboard_reader;
