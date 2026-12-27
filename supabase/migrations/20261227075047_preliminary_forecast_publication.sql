-- Preliminary publication has its own ledger. Official joins never reference it.
create role nfl_preliminary_publisher nologin noinherit;

create table nfl_market.preliminary_forecasts (
    game_id text not null,
    season smallint not null check (season >= 2026),
    week smallint not null check (week between 9 and 18),
    home_team text not null check (home_team ~ '^[A-Z]{2,3}$'),
    away_team text not null check (away_team ~ '^[A-Z]{2,3}$' and away_team <> home_team),
    kickoff_at timestamptz not null,
    generated_at timestamptz not null,
    published_at timestamptz not null default clock_timestamp(),
    inputs_received_at timestamptz not null,
    plays_received_at timestamptz not null,
    fixture_received_at timestamptz not null,
    history_week smallint not null check (history_week >= 8 and history_week < week),
    plan_sha256 text not null check (plan_sha256 ~ '^[0-9a-f]{64}$'),
    plays_sha256 text not null check (plays_sha256 ~ '^[0-9a-f]{64}$'),
    fixture_sha256 text not null check (fixture_sha256 ~ '^[0-9a-f]{64}$'),
    capture_sha256 text not null check (capture_sha256 ~ '^[0-9a-f]{64}$'),
    model_b_version text not null check (model_b_version like 'B-%'),
    challenger_version text not null check (challenger_version like 'dynamic-season-reset-%'),
    model_b_probability numeric not null check (model_b_probability between 0 and 1),
    challenger_probability numeric not null check (challenger_probability between 0 and 1),
    factors jsonb not null check (jsonb_typeof(factors) = 'object'),
    market_ticker text,
    market_observed_at timestamptz,
    market_retrieved_at timestamptz,
    yes_bid numeric,
    yes_ask numeric,
    market_evidence_sha256 text,
    primary key (game_id, generated_at),
    check (game_id = season || '_' || lpad(week::text, 2, '0') || '_' || away_team || '_' || home_team),
    check (plays_received_at <= inputs_received_at and inputs_received_at <= generated_at
        and generated_at <= fixture_received_at and fixture_received_at <= published_at
        and published_at < kickoff_at),
    check (num_nonnulls(market_ticker, market_observed_at, market_retrieved_at,
        yes_bid, yes_ask, market_evidence_sha256) in (0, 6)),
    check (market_ticker ~ '^KXNFLGAME-[A-Z0-9]+-[A-Z0-9]+$'
        and 0 < yes_bid and yes_bid <= yes_ask and yes_ask < 1
        and generated_at <= market_observed_at and market_observed_at <= market_retrieved_at
        and market_retrieved_at <= fixture_received_at
        and market_retrieved_at - market_observed_at <= interval '1 minute'
        and market_evidence_sha256 ~ '^[0-9a-f]{64}$')
);

create table nfl_market.preliminary_finals (
    game_id text not null,
    received_at timestamptz not null,
    home_score smallint not null check (home_score >= 0),
    away_score smallint not null check (away_score >= 0),
    fixture_sha256 text not null check (fixture_sha256 ~ '^[0-9a-f]{64}$'),
    primary key (game_id, received_at)
);

alter table nfl_market.preliminary_forecasts enable row level security;
alter table nfl_market.preliminary_finals enable row level security;
revoke all on nfl_market.preliminary_forecasts, nfl_market.preliminary_finals
from public, anon, authenticated;
create policy preliminary_writer_forecasts_read on nfl_market.preliminary_forecasts
    for select to nfl_preliminary_publisher using (true);
create policy preliminary_writer_forecasts_insert on nfl_market.preliminary_forecasts
    for insert to nfl_preliminary_publisher with check (true);
create policy preliminary_writer_finals_read on nfl_market.preliminary_finals
    for select to nfl_preliminary_publisher using (true);
create policy preliminary_writer_finals_insert on nfl_market.preliminary_finals
    for insert to nfl_preliminary_publisher with check (true);

create view nfl_market.dashboard_preliminary with (security_barrier = true) as
select distinct on (f.game_id)
    f.game_id, f.season, f.week, f.home_team, f.away_team, f.kickoff_at,
    f.generated_at, f.published_at, f.inputs_received_at, f.plays_received_at,
    f.history_week, f.model_b_version, f.challenger_version,
    f.model_b_probability, f.challenger_probability, f.factors,
    f.model_b_probability - lag(f.model_b_probability) over forecast_history as model_b_change,
    f.challenger_probability - lag(f.challenger_probability) over forecast_history as challenger_change,
    f.market_ticker, f.market_observed_at, f.market_retrieved_at, f.yes_bid, f.yes_ask,
    (f.yes_bid + f.yes_ask) / 2 as market_probability,
    result.home_score, result.away_score
from nfl_market.preliminary_forecasts f
left join lateral (
    select home_score, away_score
    from nfl_market.preliminary_finals r
    where r.game_id = f.game_id and r.received_at >= f.kickoff_at
    order by r.received_at desc limit 1
) result on true
window forecast_history as (partition by f.game_id order by f.generated_at)
order by f.game_id, f.generated_at desc;

revoke all on nfl_market.dashboard_preliminary from public, anon, authenticated;
grant select on nfl_market.dashboard_preliminary to nfl_dashboard_reader;
grant usage on schema nfl_market to nfl_preliminary_publisher;
grant select on nfl_market.preliminary_forecasts, nfl_market.preliminary_finals
to nfl_preliminary_publisher;
grant insert (
    game_id, season, week, home_team, away_team, kickoff_at, generated_at,
    inputs_received_at, plays_received_at, fixture_received_at, history_week,
    plan_sha256, plays_sha256, fixture_sha256, capture_sha256, model_b_version,
    challenger_version, model_b_probability, challenger_probability, factors,
    market_ticker, market_observed_at, market_retrieved_at, yes_bid, yes_ask, market_evidence_sha256
) on nfl_market.preliminary_forecasts to nfl_preliminary_publisher;
grant insert on nfl_market.preliminary_finals to nfl_preliminary_publisher;
