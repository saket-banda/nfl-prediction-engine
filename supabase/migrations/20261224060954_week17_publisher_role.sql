create role nfl_week17_publisher nologin noinherit valid until '2027-01-11 00:00:00+00';
grant usage on schema nfl_market to nfl_week17_publisher;
grant select, insert on nfl_market.games, nfl_market.contracts, nfl_market.forecasts,
    nfl_market.snapshots, nfl_market.paper_decisions, nfl_market.results,
    nfl_market.settlements to nfl_week17_publisher;
grant select on nfl_market.market_coverage, nfl_market.paired_games,
    nfl_market.paper_results to nfl_week17_publisher;
