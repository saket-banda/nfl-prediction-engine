set role service_role;
insert into nfl_market.games values (
    'synthetic', 2026, 6, 'HOME', 'AWAY', '2026-10-15T20:00Z', '2026-10-14T20:00Z', 'fixture-a'
);
insert into nfl_market.contracts values (
    'synthetic', 'HOME', 'event', 'market', 'https://example.test', repeat('1',64), '2026-10-13T00:00Z'
);
insert into nfl_market.forecasts values (
    'synthetic', '2026-10-14T20:00Z', 'prospective', 'independent', 'B', '2026-10-14T19:55Z', 0.70
), (
    'synthetic', '2026-10-14T20:00Z', 'prospective', 'combined', 'mix', '2026-10-14T19:59:35Z', 0.65
);
insert into nfl_market.snapshots (
    game_id, cutoff_at, study, observed_at, retrieved_at, yes_bid, yes_ask, yes_bid_size,
    yes_ask_size, yes_fee, no_fee, fee_reference, evidence_sha256
) values (
    'synthetic', '2026-10-14T20:00Z', 'prospective', '2026-10-14T19:59:20Z', '2026-10-14T19:59:25Z',
    0.51, 0.53, 4, 3, 0.02, 0.02, 'fee-fixture', repeat('2',64)
);
insert into nfl_market.paper_decisions values (
    'synthetic', '2026-10-14T20:00Z', 'prospective', 'independent', 'B', 'one-contract-v1',
    '2026-10-14T19:59:50Z', 'yes'
);
insert into nfl_market.results values
    ('synthetic', '2026-10-16T01:00Z', 20, 14, 'result-first'),
    ('synthetic', '2026-10-16T02:00Z', 21, 14, 'result-corrected');
insert into nfl_market.settlements values
    ('synthetic', '2026-10-16T02:00Z', 1, 'settlement-fixture');
do $$
begin
    if (select count(*) from nfl_market.paired_games) <> 2
        or not exists (select 1 from nfl_market.paired_games where arm='independent'
            and probability_difference=0.18 and home_score=21)
        or not exists (select 1 from nfl_market.paper_results where net_pnl=0.45)
        or (select count(*) from nfl_market.results) <> 2 then
        raise exception 'synthetic market results differ';
    end if;
    begin
        insert into nfl_market.paper_decisions values (
            'synthetic', '2026-10-14T20:00Z', 'prospective', 'independent', 'B', 'too-early',
            '2026-10-14T19:59:00Z', 'yes'
        );
        raise exception 'paper decision before receipt was accepted';
    exception when check_violation then null;
    end;
    begin
        update nfl_market.forecasts set home_probability=0.2;
        raise exception 'writer can update predictions';
    exception when insufficient_privilege then null;
    end;
    begin
        insert into nfl_market.forecasts values (
            'synthetic', '2026-10-14T20:00Z', 'prospective', 'independent', 'late',
            '2026-10-14T20:00:01Z', 0.4
        );
        raise exception 'late forecast was accepted';
    exception when check_violation then null;
    end;
end;
$$;
reset role;
set role anon;
do $$
begin
    if has_schema_privilege(current_user, 'nfl_market', 'usage') then
        raise exception 'anon can access the private schema';
    end if;
end;
$$;
