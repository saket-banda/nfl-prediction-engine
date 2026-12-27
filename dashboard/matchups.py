"""Render click-to-expand matchup cards from the two forecast projections."""

from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from dashboard.data import LABELS
from dashboard.teams import TEAMS

ET = ZoneInfo("America/New_York")
STYLES = """
<style>
.matchup-grid {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px;
  color:#172235; font-family:inherit; margin:4px 0 26px; align-items:start}
.matchup-card {border:1px solid #d8e1ec; border-radius:16px; background:#f8faff;
  overflow:hidden; box-shadow:0 3px 8px #1528410c}
.matchup-card summary {display:block; padding:18px 20px 15px; cursor:pointer; list-style:none}
.matchup-card summary::-webkit-details-marker {display:none}
.matchup-card summary:hover {background:#eef4fe}
.matchup-card summary:focus-visible {outline:3px solid #3266a8; outline-offset:-4px}
.matchup-top,.matchup-end {display:flex; justify-content:space-between; align-items:center;
  gap:10px; flex-wrap:wrap; font-size:.78rem; color:#4e5e74}
.matchup-kickoff {font-weight:600}
.matchup-status {border-radius:30px; padding:4px 9px; background:#e7edf5; color:#34445b;
  font-weight:700; white-space:nowrap}
.matchup-status.preliminary {background:#fff0ce; color:#74460c}
.matchup-status.official {background:#e0efe6; color:#1e5d3e}
.matchup-teams {display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);
  gap:12px; align-items:center; margin:15px 0 10px}
.matchup-team {display:flex; align-items:center; gap:9px; min-width:0}
.matchup-team.home {flex-direction:row-reverse; text-align:right}
.matchup-team img {width:44px; height:44px; object-fit:contain; flex:none}
.matchup-team strong {display:block; line-height:1.18; font-size:.82rem; overflow-wrap:anywhere}
.matchup-team b {display:block; font-size:1.47rem; font-variant-numeric:tabular-nums; line-height:1.25}
.matchup-at {font-size:.77rem; color:#53647a}
.matchup-bar {display:flex; height:10px; border-radius:6px; overflow:hidden; background:#e0e7f1;
  box-shadow:inset 0 0 0 1px #b4c1d3}
.matchup-bar i {display:block; height:100%}
.matchup-bar i+i {border-left:2px solid #f8faff}
.matchup-end {margin-top:10px}
.matchup-open {font-weight:700; color:#2b5180}
.matchup-open::after {content:" +"}
.matchup-card[open] .matchup-open::after {content:" −"}
.matchup-detail {padding:16px 20px 20px; border-top:1px solid #d8e1ec; background:#fff}
.matchup-detail dl {display:grid; grid-template-columns:auto minmax(0,1fr); gap:7px 12px;
  margin:0 0 16px; font-size:.83rem}
.matchup-detail dt {color:#445670}
.matchup-detail dd {text-align:right; margin:0; overflow-wrap:anywhere}
.matchup-detail h4 {font-size:.9rem; margin:12px 0 8px}
.matchup-detail table {width:100%; font-size:.8rem; text-align:right; border-collapse:collapse}
.matchup-detail td,.matchup-detail th {padding:5px 4px; border-bottom:1px solid #e4ebf3}
.matchup-detail td:first-child,.matchup-detail th:first-child {text-align:left}
.matchup-detail small {display:block; color:#4e5e74; margin-top:10px; overflow-wrap:anywhere}
@media (max-width:960px) {.matchup-grid {grid-template-columns:minmax(0,1fr)}}
@media (max-width:420px) {
  .matchup-card summary,.matchup-detail {padding-inline:11px}
  .matchup-team img {width:31px;height:31px}
  .matchup-team b {font-size:1.2rem}
  .matchup-team {gap:5px}
  .matchup-teams {gap:6px}
}
</style>
"""

FACTOR_LABELS = {
    "point_margin": "Recent point margin per game",
    "pass_offense_yp": "Passing yards per play",
    "run_offense_yp": "Rushing yards per play",
    "pass_defense_yp": "Passing yards allowed per play",
    "run_defense_yp": "Rushing yards allowed per play",
    "rating_points": "Challenger estimated scoring points",
}
EMPTY = "—"


def eastern(stamp):
    return datetime.fromisoformat(stamp).astimezone(ET).strftime("%a, %b %d · %I:%M %p ET")


def number(value, spec, *, scale=1, suffix=""):
    return EMPTY if value is None else f"{value * scale:{spec}}{suffix}"


def team_line(team, side, probability):
    name, color, slug = TEAMS.get(team, (team, "#798aa2", None))
    logo = (
        f'<img src="https://a.espncdn.com/i/teamlogos/nfl/500/{slug}.png" '
        'alt="" loading="lazy" width="44" height="44">'
        if slug
        else ""
    )
    markup = (
        f'<div class="matchup-team {side}">{logo}<div><strong>{escape(name)}</strong>'
        f"<b>{number(probability, '.1%')}</b></div></div>"
    )
    return markup, color


def stat_table(game, context):
    factors = game.get("factors", {})
    if factors:
        rows = [
            (label, [factors.get(f"{side}_{key}") for side in ("away", "home")])
            for key, label in FACTOR_LABELS.items()
        ]
        heading = "Verified model inputs"
        note = (
            "Recent form uses eight completed games per team. "
            "Estimated scoring points are an input to the challenger."
        )
    elif context.get(game["away_team"]) or context.get(game["home_team"]):
        rows = [
            (key, [context.get(game[f"{side}_team"], {}).get(key) for side in ("away", "home")])
            for key in ("Games", "Wins", "Losses", "Ties", "Recent point margin per game")
        ]
        heading = "Earlier published team results"
        note = "Coverage reflects the official dashboard’s available finals."
    else:
        return ""
    content = "".join(
        f"<tr><td>{label}</td><td>{number(away, '.2f')}</td><td>{number(home, '.2f')}</td></tr>"
        for label, (away, home) in rows
    )
    return (
        f"<h4>{heading}</h4><table><thead><tr><th>Statistic</th>"
        f"<th>{escape(game['away_team'])}</th><th>{escape(game['home_team'])}</th></tr>"
        f"</thead><tbody>{content}</tbody></table><small>{note}</small>"
    )


def matchup_details(game, context):
    probabilities = game["probabilities"]
    market = game.get("market_probability")
    details = [
        (LABELS[arm], number(probabilities.get(arm), ".1%"))
        for arm in LABELS
        if arm != "kalshi"
    ]
    details.append(("Kalshi midpoint", number(market, ".1%")))
    for arm in ("independent", "shadow"):
        probability = probabilities.get(arm)
        gap = None if probability is None or market is None else probability - market
        details.append(
            (f"{LABELS[arm]} − Kalshi", number(gap, "+.1f", scale=100, suffix=" pp"))
        )
    for key, label in (("yes_bid", "YES bid"), ("yes_ask", "YES ask")):
        details.append((label, number(game.get(key), ".1f", scale=100, suffix="¢")))
    final = EMPTY
    if game.get("home_score") is not None:
        final = f"{game['away_score']}–{game['home_score']}"
    details.append(("Final score · away–home", final))
    if game.get("forecast_type") == "preliminary":
        details.append(("Verified history", f"Through Week {game['history_week']}"))
        for arm, change in game["changes"].items():
            formatted = EMPTY if change is None else f"{round(100 * change, 2) + 0.0:+.2f} pp"
            details.append((f"{LABELS[arm]} change", formatted))
        for key, label in (
            ("inputs_received_at", "Model inputs received"),
            ("plays_received_at", "Play data received"),
            ("market_retrieved_at", "Kalshi book received"),
            ("published_at", "Published"),
        ):
            details.append((label, game.get(key) or EMPTY))
    for arm, value in game.get("timestamps", {}).items():
        details.append((f"{LABELS[arm]} generated", value))
    details.append(("Kalshi quote observed", game.get("observed_at") or EMPTY))
    if game.get("forecast_type") == "official":
        details.append(("Official cutoff", game["cutoff_at"]))
    rows = "".join(
        f"<dt>{escape(label)}</dt><dd>{escape(value)}</dd>" for label, value in details
    )
    model_versions = "".join(
        f"<small>{LABELS[arm]} · {escape(version)}</small>"
        for arm, version in game.get("model_versions", {}).items()
    )
    return (
        f'<div class="matchup-detail"><dl>{rows}</dl>{stat_table(game, context)}'
        f"{model_versions}</div>"
    )


def quote_status(game, clock):
    if clock >= datetime.fromisoformat(game["kickoff_at"]):
        return "Last pregame forecast"
    received = game.get("market_retrieved_at")
    if received is None:
        return "Kalshi quote unavailable"
    if clock - datetime.fromisoformat(received) > timedelta(minutes=45):
        return "Kalshi quote older than 45 min"
    local = datetime.fromisoformat(received).astimezone(ET)
    return f"Kalshi updated {local:%I:%M %p} ET"


def matchup_card(game, arm, context, clock):
    home_probability = game["probabilities"].get(arm)
    away_probability = None if home_probability is None else 1 - home_probability
    away, away_color = team_line(game["away_team"], "away", away_probability)
    home, home_color = team_line(game["home_team"], "home", home_probability)
    kind = game.get("forecast_type", "pending")
    status = {
        "preliminary": "Preliminary",
        "official": "Official",
        "pending": "Awaiting official",
    }[kind]
    segments = ""
    signal = "Forecast pending"
    if home_probability is not None:
        segments = (
            f'<i style="width:{away_probability:.8%};background:{away_color}"></i>'
            f'<i style="width:{home_probability:.8%};background:{home_color}"></i>'
        )
        signal = f"Confidence · {100 * abs(home_probability - 0.5):.1f} pp from 50%"
    freshness = (
        f'<div class="matchup-end">{quote_status(game, clock)}</div>'
        if kind == "preliminary"
        else ""
    )
    return (
        '<details class="matchup-card"><summary>'
        f'<div class="matchup-top"><span class="matchup-kickoff">{eastern(game["kickoff_at"])}</span>'
        f'<span class="matchup-status {kind}">{status}</span></div>'
        f'<div class="matchup-teams">{away}<span class="matchup-at">at</span>{home}</div>'
        f'<div class="matchup-bar" aria-hidden="true">{segments}</div>'
        f'<div class="matchup-end"><span>{signal}</span><span class="matchup-open">Details</span></div>'
        f"{freshness}</summary>{matchup_details(game, context)}</details>"
    )


def render_matchups(st, games, arm, context, clock):
    cards = "".join(matchup_card(game, arm, context, clock) for game in games)
    st.html(f'{STYLES}<div class="matchup-grid">{cards}</div>')
