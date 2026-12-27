-- Apply only after pilot closeout and a scoped-role rehearsal.
begin;
create role nfl_weekly_publisher nologin noinherit;
create table nfl_market.weekly_archive (
    season integer not null check (season >= 2026),
    week integer not null check (week between 1 and 18),
    phase text not null check (phase in ('capture', 'settlement')),
    file text not null,
    digest text not null check (digest ~ '^[0-9a-f]{64}$'),
    payload bytea not null,
    archived_at timestamptz not null default clock_timestamp(),
    primary key (season, week, phase, file),
    check ((season, week) > (2026, 17))
);
create trigger append_only before update or delete or truncate
on nfl_market.weekly_archive for each statement
execute function nfl_market.reject_changes();
revoke all on nfl_market.weekly_archive from public, anon, authenticated, service_role;
grant usage on schema nfl_market to nfl_weekly_publisher;
grant select, insert on nfl_market.games, nfl_market.contracts, nfl_market.forecasts,
    nfl_market.snapshots, nfl_market.paper_decisions, nfl_market.results,
    nfl_market.settlements, nfl_market.weekly_archive to nfl_weekly_publisher;
commit;
