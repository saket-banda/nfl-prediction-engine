-- Read-only operator audit for the frozen 2026 prospective slate.
with slate as (
    select '2026_17_' || suffix as game_id, timestamptz '2026-12-31 01:15+00' as cutoff_at
    from unnest(array[
        'BAL_CIN', 'BUF_MIA', 'DEN_NE', 'DET_CHI', 'HOU_GB', 'IND_CLE', 'KC_LAC', 'LAR_TB',
        'LV_ARI', 'MIN_NYJ', 'NO_ATL', 'NYG_DAL', 'PHI_SF', 'PIT_TEN', 'SEA_CAR', 'WAS_JAX'
    ]) as keys(suffix)
), models(model, model_version) as (
    values
        ('Model B', 'B-fe0ac39784f2cba348eec4506b4696e20edfe6825bdc039199baa76ef913f74a'),
        ('Dynamic scoring', 'dynamic-season-reset-833b995f5366c83afbac48d9ed9713510e3e78bec04f31b3053ed483e0a75cc0')
), checked as (
    select s.game_id, m.model, d.side, d.price, d.fee, d.payout, d.net_pnl,
        case
            when o.game_id is null or p.game_id is null then 'missing dashboard odds'
            when not (
                p.generated_at <= s.cutoff_at
                and p.observed_at between s.cutoff_at - interval '1 minute' and s.cutoff_at
                and p.retrieved_at between p.observed_at and s.cutoff_at
                and p.market_probability = (p.yes_bid + p.yes_ask) / 2
            ) then 'invalid forecast or quote'
            when d.game_id is null then 'missing dashboard paper decision'
            when d.decided_at not between greatest(p.generated_at, p.retrieved_at) and s.cutoff_at
                then 'invalid decision timestamp'
            when o.outcome_revision is null or o.home_score is null or o.away_score is null
                then 'missing final score'
            when t.game_id is null then 'missing exchange settlement'
            when d.side = 'skip' and num_nonnulls(d.price, d.fee, d.size, d.payout, d.net_pnl) <> 0
                then 'unexpected cash flow on skip'
            when d.side <> 'skip' and (
                d.settlement_revision is distinct from t.published_at
                or d.price is distinct from case d.side when 'yes' then p.yes_ask else 1 - p.yes_bid end
                or d.fee is distinct from case d.side when 'yes' then p.yes_fee else p.no_fee end
                or d.fee is null
                or coalesce(d.size, 0) < 1
                or d.payout is distinct from case d.side when 'yes' then t.yes_payout else 1 - t.yes_payout end
                or d.net_pnl is distinct from d.payout - d.price - d.fee
            ) then 'invalid paper cash flow'
        end as issue
    from slate s
    cross join models m
    left join nfl_market.dashboard_odds o
        on (o.game_id, o.cutoff_at, o.model_version) = (s.game_id, s.cutoff_at, m.model_version)
        and o.season = 2026 and o.week = 17
    left join nfl_market.paired_games p
        on (p.game_id, p.cutoff_at, p.study, p.arm, p.model_version) =
           (o.game_id, o.cutoff_at, o.study, o.arm, o.model_version)
    left join nfl_market.dashboard_paper d
        on (d.game_id, d.cutoff_at, d.model_version) = (s.game_id, s.cutoff_at, m.model_version)
        and d.season = 2026 and d.week = 17 and d.strategy_version = 'one-contract-v1'
    left join lateral (
        select game_id, published_at, yes_payout
        from nfl_market.settlements
        where game_id = o.game_id
        order by published_at desc limit 1
    ) t on true
)
select model,
    count(*) filter (where issue is null) as verified_games,
    coalesce(jsonb_object_agg(game_id, issue order by game_id)
        filter (where issue is not null), '{}'::jsonb) as game_issues,
    case when count(issue) = 0 then count(*) filter (where side <> 'skip') end as trades,
    case when count(issue) = 0 then coalesce(sum(fee), 0) end as paper_fees,
    case when count(issue) = 0 then coalesce(sum(price + fee), 0) end as paper_cost,
    case when count(issue) = 0 then coalesce(sum(payout), 0) end as paper_payout,
    case when count(issue) = 0 then coalesce(sum(net_pnl), 0) end as paper_net_pnl,
    case when count(issue) = 0 then sum(net_pnl) / nullif(sum(price + fee), 0) end as return_on_cost
from checked
group by model
order by model;
