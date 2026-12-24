-- Keep raw evidence outside the default PostgREST schema.
create schema nfl_market;
revoke all on schema nfl_market from public;

create table nfl_market.games (
    game_id text primary key,
    season smallint not null,
    week smallint not null check (week between 1 and 18),
    home_team text not null,
    away_team text not null check (away_team <> home_team),
    kickoff_at timestamptz not null,
    cutoff_at timestamptz not null check (cutoff_at < kickoff_at),
    schedule_revision text not null,
    unique (game_id, cutoff_at),
    unique (game_id, home_team)
);

-- One reviewed full-game home-team YES strike per schedule key.
create table nfl_market.contracts (
    game_id text primary key,
    home_team text not null,
    event_ticker text not null unique,
    market_ticker text not null unique,
    rules_url text not null,
    evidence_sha256 text not null check (evidence_sha256 ~ '^[0-9a-f]{64}$'),
    verified_at timestamptz not null,
    foreign key (game_id, home_team) references nfl_market.games (game_id, home_team)
);

create table nfl_market.forecasts (
    game_id text not null,
    cutoff_at timestamptz not null,
    study text not null check (study in ('historical', 'prospective')),
    arm text not null check (arm in ('independent', 'combined')),
    model_version text not null,
    generated_at timestamptz not null,
    home_probability numeric not null check (home_probability between 0 and 1),
    primary key (game_id, cutoff_at, study, arm, model_version),
    foreign key (game_id, cutoff_at) references nfl_market.games (game_id, cutoff_at),
    check (study <> 'prospective' or generated_at <= cutoff_at)
);

-- At most one selected quote per game, cutoff and study. Archive bars carry no depth.
create table nfl_market.snapshots (
    game_id text not null references nfl_market.contracts (game_id),
    cutoff_at timestamptz not null,
    study text not null check (study in ('historical', 'prospective')),
    observed_at timestamptz not null,
    retrieved_at timestamptz not null,
    yes_bid numeric not null check (yes_bid > 0),
    yes_ask numeric not null check (yes_ask >= yes_bid and yes_ask < 1),
    yes_bid_size numeric,
    yes_ask_size numeric,
    yes_fee numeric check (yes_fee >= 0 and yes_fee < 'Infinity'::numeric),
    no_fee numeric check (no_fee >= 0 and no_fee < 'Infinity'::numeric),
    fee_reference text,
    home_probability numeric generated always as ((yes_bid + yes_ask) / 2) stored,
    evidence_sha256 text not null check (evidence_sha256 ~ '^[0-9a-f]{64}$'),
    primary key (game_id, cutoff_at, study),
    foreign key (game_id, cutoff_at) references nfl_market.games (game_id, cutoff_at),
    check (observed_at <= cutoff_at and observed_at >= cutoff_at - interval '1 minute'),
    check (retrieved_at >= observed_at),
    check (
        (study = 'historical' and yes_bid_size is null and yes_ask_size is null)
        or (study = 'prospective' and retrieved_at <= cutoff_at
            and yes_bid_size is not null and yes_ask_size is not null
            and yes_bid_size > 0 and yes_bid_size < 'Infinity'::numeric
            and yes_ask_size > 0 and yes_ask_size < 'Infinity'::numeric)
    ),
    check ((fee_reference is null and yes_fee is null and no_fee is null)
        or (fee_reference is not null and yes_fee is not null and no_fee is not null))
);

create table nfl_market.results (
    game_id text not null references nfl_market.games (game_id),
    published_at timestamptz not null,
    home_score smallint not null check (home_score >= 0),
    away_score smallint not null check (away_score >= 0),
    source_revision text not null,
    primary key (game_id, published_at)
);

create table nfl_market.settlements (
    game_id text not null references nfl_market.contracts (game_id),
    published_at timestamptz not null,
    yes_payout numeric not null check (yes_payout between 0 and 1),
    source_revision text not null,
    primary key (game_id, published_at)
);

-- Freeze the paper decision before the cutoff. One contract per eligible game.
create table nfl_market.paper_decisions (
    game_id text not null,
    cutoff_at timestamptz not null,
    study text not null default 'prospective' check (study = 'prospective'),
    arm text not null default 'independent' check (arm = 'independent'),
    model_version text not null,
    strategy_version text not null,
    decided_at timestamptz not null check (decided_at <= cutoff_at),
    side text not null check (side in ('yes', 'no', 'skip')),
    primary key (game_id, cutoff_at, model_version, strategy_version),
    foreign key (game_id, cutoff_at, study, arm, model_version)
        references nfl_market.forecasts (game_id, cutoff_at, study, arm, model_version),
    foreign key (game_id, cutoff_at, study)
        references nfl_market.snapshots (game_id, cutoff_at, study)
);

create function nfl_market.check_decision_time() returns trigger
language plpgsql set search_path = '' as $$
begin
    if not exists (
        select 1 from nfl_market.forecasts f
        join nfl_market.snapshots s using (game_id, cutoff_at, study)
        where (f.game_id, f.cutoff_at, f.study, f.arm, f.model_version) =
              (new.game_id, new.cutoff_at, new.study, new.arm, new.model_version)
          and new.decided_at >= greatest(f.generated_at, s.retrieved_at)
    ) then
        raise check_violation using message = 'Paper decision precedes forecast or quote receipt';
    end if;
    return new;
end;
$$;

create trigger check_decision_time before insert on nfl_market.paper_decisions
for each row execute function nfl_market.check_decision_time();

create function nfl_market.reject_changes() returns trigger
language plpgsql set search_path = '' as $$
begin
    raise exception 'Market evidence is append-only';
end;
$$;

do $$
declare relation text;
begin
    foreach relation in array array[
        'games', 'contracts', 'forecasts', 'snapshots', 'results', 'settlements', 'paper_decisions'
    ] loop
        execute format(
            'create trigger append_only before update or delete or truncate on nfl_market.%I
             for each statement execute function nfl_market.reject_changes()', relation
        );
    end loop;
end;
$$;

create view nfl_market.paired_games as
select f.game_id, g.season, g.week, g.home_team, g.away_team, f.cutoff_at,
       f.study, f.arm, f.model_version, f.generated_at, s.observed_at, s.retrieved_at,
       c.market_ticker, s.yes_bid, s.yes_ask, s.yes_bid_size, s.yes_ask_size,
       s.yes_fee, s.no_fee, f.home_probability as model_probability,
       s.home_probability as market_probability,
       f.home_probability - s.home_probability as probability_difference,
       r.home_score, r.away_score, r.published_at as outcome_revision
from nfl_market.forecasts f
join nfl_market.games g using (game_id, cutoff_at)
join nfl_market.snapshots s using (game_id, cutoff_at, study)
join nfl_market.contracts c using (game_id)
left join lateral (
    select * from nfl_market.results r where r.game_id = f.game_id
    order by r.published_at desc limit 1
) r on true;

create view nfl_market.market_coverage as
select g.season, g.week, f.study, f.arm, f.model_version,
       count(*) as forecasts, count(s.game_id) as matched_quotes
from nfl_market.forecasts f
join nfl_market.games g using (game_id, cutoff_at)
left join nfl_market.snapshots s using (game_id, cutoff_at, study)
group by g.season, g.week, f.study, f.arm, f.model_version;

create view nfl_market.paper_results as
with priced as (
    select d.*, g.season, g.week,
           case d.side when 'yes' then s.yes_ask when 'no' then 1 - s.yes_bid end as price,
           case d.side when 'yes' then s.yes_fee when 'no' then s.no_fee end as fee,
           case d.side when 'yes' then s.yes_ask_size when 'no' then s.yes_bid_size end as size,
           case d.side when 'yes' then t.yes_payout when 'no' then 1 - t.yes_payout end as payout,
           t.published_at as settlement_revision
    from nfl_market.paper_decisions d
    join nfl_market.games g using (game_id, cutoff_at)
    join nfl_market.snapshots s using (game_id, cutoff_at, study)
    left join lateral (
        select * from nfl_market.settlements t where t.game_id = d.game_id
        order by t.published_at desc limit 1
    ) t on true
)
select priced.*, case when size >= 1 then payout - price - fee end as net_pnl
from priced;

-- Direct database jobs only. Future dashboard credentials need only the read views.
revoke all on all tables in schema nfl_market from public, anon, authenticated, service_role;
grant usage on schema nfl_market to service_role;
grant select, insert on all tables in schema nfl_market to service_role;
revoke insert on nfl_market.paired_games, nfl_market.paper_results, nfl_market.market_coverage
from service_role;
