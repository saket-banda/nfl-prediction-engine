"""Seal matched forecasts and evaluate the registered XGBoost comparisons."""

from collections import defaultdict
from pathlib import Path
from random import Random

import numpy as np

from .baseline import write_record
from .development_comparison import MIN_GAIN, _metrics, check_probabilities
from .p01 import A06, RECENT_START, CoverageError
from .p01_scoring import BLOCK_LENGTHS, BOOTSTRAP_SEED, RESAMPLES
from .p01_selection import _log_loss
from .retrospective import fingerprint
from .timing import POLICIES
from .xgboost_controls import MATCHES, read_json

ARMS = ("B", "DynamicScoring", *MATCHES)
METRICS = ("log_loss", "brier", "accuracy_pp")


def verified_outer(
    folder: Path,
    calendars: dict,
    seal: dict | None = None,
    *,
    arms: tuple = ARMS,
    snapshot: str = A06,
) -> tuple[dict, dict]:
    """Read each persisted slate once and bind its exact content before scoring."""
    if set(calendars) != set(POLICIES) or calendars["primary"] != calendars["sensitivity"]:
        raise CoverageError("The registered policies must share the same target calendar.")
    forecasts, fingerprints = {}, {}
    for policy, calendar in calendars.items():
        forecasts[policy], fingerprints[policy] = {}, {}
        directory = folder / policy / "outer_predictions"
        expected = {f"{year}-W{week:02}.json" for year, week in calendar}
        if {file.name for file in directory.iterdir()} != expected:
            raise CoverageError(f"Missing or unexpected outer forecasts for {policy}.")
        for (year, week), keys in sorted(calendar.items()):
            path = directory / f"{year}-W{week:02}.json"
            digest = fingerprint(path)
            row = read_json(path)
            if (
                digest != fingerprint(path)
                or (row["snapshot"], row["policy"], row["season"], row["week"])
                != (snapshot, policy, year, week)
                or row["target_cutoffs"] != keys
                or set(row["arms"]) != set(arms)
            ):
                raise CoverageError(
                    f"Invalid persisted forecast cohort for {policy} {year} W{week}."
                )
            for probabilities in row["arms"].values():
                check_probabilities(probabilities, keys)
            forecasts[policy][year, week] = row["arms"]
            fingerprints[policy][path.name] = digest
    if seal is not None and fingerprints != seal:
        raise CoverageError("Outer forecasts differ from the sealed files.")
    return forecasts, fingerprints


def block_draws(slates: list, block: int, draws: int) -> np.ndarray:
    """Generate shared circular week counts with season-stratified consecutive blocks."""
    by_season = defaultdict(list)
    for index, (year, _) in enumerate(slates):
        by_season[year].append(index)
    rng = Random(BOOTSTRAP_SEED)
    counts = np.zeros((draws, len(slates)), dtype=np.int16)
    for row in counts:
        for weeks in by_season.values():
            size = len(weeks)
            for offset in range(0, size, block):
                start = rng.randrange(size)
                for step in range(min(block, size - offset)):
                    row[weeks[(start + step) % size]] += 1
    return counts


def paired_weeks(slates, calendar, forecasts, scores) -> tuple[np.ndarray, np.ndarray]:
    """Return week-by-contrast metric numerators and the game denominators."""
    totals, counts = [], []
    for slate in slates:
        week = []
        for game in calendar[slate]:
            home, away = scores[game]
            outcome = int(home > away)
            decided = home != away
            row = []
            for arm, control in MATCHES.items():
                p, q = (forecasts[slate][name][game] for name in (arm, control))
                row.append(
                    (
                        _log_loss(p, outcome) - _log_loss(q, outcome),
                        (p - outcome) ** 2 - (q - outcome) ** 2,
                        100
                        * (int((p >= 0.5) == bool(outcome)) - int((q >= 0.5) == bool(outcome)))
                        if decided
                        else 0,
                    )
                )
            week.append(row)
        games = list(calendar[slate])
        decided_count = sum(scores[game][0] != scores[game][1] for game in games)
        counts.append((len(games), len(games), decided_count))
        totals.append(np.array(week).sum(axis=0))
    return np.asarray(totals), np.asarray(counts)


def period_report(slates, calendar, forecasts, scores, *, intervals: bool, draws: int) -> dict:
    paired, eligible = paired_weeks(slates, calendar, forecasts, scores)
    games = [(slate, game) for slate in slates for game in calendar[slate]]
    outcomes = [scores[game] for _, game in games]
    reports = {
        "arms": {
            arm: _metrics([forecasts[slate][arm][game] for slate, game in games], outcomes)
            for arm in ARMS
        },
        "contrasts": {},
    }
    subsamples = {}
    if intervals:
        for block in BLOCK_LENGTHS:
            weights = block_draws(slates, block, draws)
            denominators = (weights @ eligible)[:, None, :]
            numerators = np.einsum("dw,wcm->dcm", weights, paired)
            subsamples[block] = np.divide(
                numerators,
                denominators,
                out=np.full(numerators.shape, np.nan),
                where=denominators > 0,
            )
    for contrast, (arm, control) in enumerate(MATCHES.items()):
        report = {}
        for index, metric in enumerate(METRICS):
            count = eligible[:, index].sum()
            mean = float(paired[:, contrast, index].sum() / count) if count else None
            summaries = {}
            for block, samples in subsamples.items():
                if block != 3 and metric != "log_loss":
                    continue
                sample = samples[:, contrast, index]
                defined = sample[np.isfinite(sample)]
                summaries[str(block)] = {
                    "defined_draws": len(defined),
                    "interval_95": np.quantile(defined, [0.025, 0.975]).tolist()
                    if len(defined)
                    else None,
                }
            report[metric] = {"mean": mean, "blocks": summaries}
        reports["contrasts"][f"{arm}_minus_{control}"] = report
    return reports


def evaluate(folder: Path, calendars: dict, score, *, draws: int = RESAMPLES) -> dict:
    _, fingerprints = verified_outer(folder, calendars)
    seal = folder / "outer_seal.json"
    write_record(seal, {"snapshot": A06, "files": fingerprints})
    forecasts, _ = verified_outer(folder, calendars, read_json(seal)["files"])
    calendar = calendars["primary"]
    scores = {game: score(game) for keys in calendar.values() for game in keys}
    periods = defaultdict(list)
    for slate in sorted(calendar):
        periods["development"].append(slate)
        periods[str(slate[0])].append(slate)
        if slate[0] >= RECENT_START:
            periods["recent"].append(slate)
    reports, screens = {}, {}
    for policy, predictions in forecasts.items():
        reports[policy] = {
            period: period_report(
                slates,
                calendar,
                predictions,
                scores,
                intervals=period in ("development", "recent"),
                draws=draws,
            )
            for period, slates in periods.items()
        }
        screens[policy] = {}
        for name, metrics in reports[policy]["development"]["contrasts"].items():
            loss = metrics["log_loss"]
            screens[policy][name] = (
                loss["mean"] <= -MIN_GAIN and loss["blocks"]["3"]["interval_95"][1] < 0
            )
    return {
        "study": "retrospective",
        "evidence": "revised_only",
        "snapshot": A06,
        "policies": reports,
        "screens": screens,
        "advance": all(passed for policy in screens.values() for passed in policy.values()),
        "minimum_log_loss_gain": MIN_GAIN,
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": draws, "weeks": list(BLOCK_LENGTHS)},
    }


def reliability_plot(path: Path, report: dict) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    colors = ("#285989", "#27785f", "#a44720", "#8c4d86")
    markers = ("o", "s", "^", "D")
    labels = ("Model B", "Dynamic scoring", "XGBoost on B inputs", "XGBoost on dynamic inputs")
    fig = Figure(figsize=(10, 8))
    FigureCanvasAgg(fig)
    axes = fig.subplots(2, 2, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.10, right=0.98, bottom=0.18, top=0.89, wspace=0.10, hspace=0.23)
    for axes_row, (policy, periods) in zip(axes, report["policies"].items(), strict=True):
        for ax, (period, title) in zip(
            axes_row, (("development", "2017–2023"), ("recent", "2022–2023")), strict=True
        ):
            ax.plot([0, 1], [0, 1], color="#9da7b3", linestyle="--", linewidth=1)
            for arm, label, color, marker in zip(ARMS, labels, colors, markers, strict=True):
                bands = periods[period]["arms"][arm]["calibration"]
                ax.plot(
                    [row["mean_probability"] if row["count"] else np.nan for row in bands],
                    [row["observed_rate"] if row["count"] else np.nan for row in bands],
                    marker=marker,
                    color=color,
                    linewidth=1.4,
                    label=label,
                )
            timing = "Primary" if policy == "primary" else "One-week lag"
            ax.set(title=f"{timing} · {title}", xlim=(0, 1), ylim=(0, 1))
            ax.grid(alpha=0.2)
    fig.supxlabel("Mean forecast home-win probability", y=0.11)
    fig.supylabel("Observed home-win frequency")
    fig.suptitle("A06 reliability across five probability bands")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.02), ncols=2)
    with path.open("xb") as file:
        fig.savefig(file, format="png", dpi=170)
