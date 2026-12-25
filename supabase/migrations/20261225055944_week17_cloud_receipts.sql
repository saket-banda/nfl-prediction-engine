create table nfl_market.week17_cloud_archive (
    phase text not null check (phase in ('capture', 'settlement')),
    file text not null,
    digest text not null check (digest ~ '^[0-9a-f]{64}$'),
    payload bytea not null,
    archived_at timestamptz not null default clock_timestamp(),
    primary key (phase, file)
);
create trigger append_only before update or delete or truncate
on nfl_market.week17_cloud_archive for each statement
execute function nfl_market.reject_changes();

create role nfl_week17_cloud nologin noinherit valid until '2027-01-11 00:00:00+00';
revoke all on nfl_market.week17_cloud_archive from public, anon, authenticated, service_role;
grant usage on schema nfl_market to nfl_week17_cloud;
grant select, insert on nfl_market.games, nfl_market.contracts, nfl_market.forecasts,
    nfl_market.snapshots, nfl_market.paper_decisions, nfl_market.results,
    nfl_market.settlements, nfl_market.week17_cloud_archive to nfl_week17_cloud;
