"""Score sealed schedule experiments on common A06 games and week-block draws."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .baseline import write_record
from .development_comparison import MIN_GAIN, _metrics
from .p01 import A06, RECENT_START
from .p01_scoring import BLOCK_LENGTHS, BOOTSTRAP_SEED, RESAMPLES
from .schedule_features import GROUPS
from .xgboost_controls import read_json
from .xgboost_evaluation import METRICS, block_draws, verified_outer

LEARNERS = ("logistic", "xgboost")
CONTROL = {learner: f"{learner}_B" for learner in LEARNERS}


@dataclass(frozen=True)
class FeaturePanel:
    parents: dict[str, str]
    title: str
    adjusted_upper_key: str = "primary_upper_99_5"

    @property
    def feature_tests(self) -> dict:
        return {
            f"{learner}_{group}": {f"{learner}_{group}": 1, f"{learner}_{parent}": -1}
            for group, parent in self.parents.items()
            for learner in LEARNERS
        }

    @property
    def arms(self) -> tuple:
        return (*CONTROL.values(), *self.feature_tests)

    @property
    def primary_upper(self) -> float:
        return 1 - 0.05 / len(self.feature_tests)

    @property
    def contrasts(self) -> dict:
        return (
            self.feature_tests
            | {
                f"learner_{group}": {f"xgboost_{group}": 1, f"logistic_{group}": -1}
                for group in ("B", *self.parents)
            }
            | {
                f"interaction_{group}": self.feature_tests[f"xgboost_{group}"]
                | {
                    arm: -weight
                    for arm, weight in self.feature_tests[f"logistic_{group}"].items()
                }
                for group in self.parents
            }
            | {
                f"raw_{learner}_{group}": {f"{learner}_{group}": 1, CONTROL[learner]: -1}
                for group, parent in self.parents.items()
                if parent != "B"
                for learner in LEARNERS
            }
        )


SCHEDULE = FeaturePanel(dict.fromkeys(GROUPS, "B"), "schedule features")
FEATURE_TESTS = SCHEDULE.feature_tests
ARMS = SCHEDULE.arms


def weekly_scores(slates, calendar, forecasts, scores, panel):
    """Keep the full common cohort for probability scores and decided games for accuracy."""
    arms = panel.arms
    weeks, counts = [], []
    for slate in slates:
        keys = list(calendar[slate])
        labels = np.array([scores[game][0] > scores[game][1] for game in keys])[:, None]
        decided = np.array([scores[game][0] != scores[game][1] for game in keys])[:, None]
        probs = np.array([[forecasts[slate][arm][game] for arm in arms] for game in keys])
        clipped = np.clip(probs, 1e-15, 1 - 1e-15)
        losses = np.where(labels, -np.log(clipped), -np.log1p(-clipped))
        brier = (probs - labels) ** 2
        winner = ((probs >= 0.5) == labels) & decided
        weeks.append(
            np.stack([losses.sum(axis=0), brier.sum(axis=0), 100 * winner.sum(axis=0)], axis=1)
        )
        counts.append((len(keys), len(keys), int(decided.sum())))
    contrast_matrix = np.array(
        [[weights.get(arm, 0) for arm in arms] for weights in panel.contrasts.values()]
    )
    return np.einsum("ca,wam->wcm", contrast_matrix, weeks), np.asarray(counts)


def empirical_intervals(indices, weekly, counts):
    numerators = np.einsum("dw,wcm->dcm", indices, weekly, optimize=True)
    denominators = (indices @ counts)[:, None, :]
    return np.divide(
        numerators, denominators, out=np.full(numerators.shape, np.nan), where=denominators > 0
    )


def period_report(
    slates, calendar, forecasts, scores, draws: dict, *, adjust=False, panel=SCHEDULE
):
    weekly, eligible = weekly_scores(slates, calendar, forecasts, scores, panel)
    matched = [(slate, game) for slate in slates for game in calendar[slate]]
    outcomes = [scores[game] for _, game in matched]
    sample = {
        block: empirical_intervals(weights, weekly, eligible)
        for block, weights in draws.items()
    }
    contrasts = {}
    for index, name in enumerate(panel.contrasts):
        metrics = {}
        for i, metric in enumerate(METRICS):
            n = int(eligible[:, i].sum())
            value = float(weekly[:, index, i].sum() / n) if n else None
            blocks = {}
            for block, estimates in sample.items():
                if block != 3 and metric != "log_loss":
                    continue
                values = estimates[:, index, i]
                defined = values[np.isfinite(values)]
                blocks[str(block)] = {
                    "defined_draws": len(defined),
                    "interval_95": np.quantile(defined, [0.025, 0.975]).tolist()
                    if len(defined)
                    else None,
                }
                if (
                    adjust
                    and block == 3
                    and metric == "log_loss"
                    and name in panel.feature_tests
                ):
                    blocks[str(block)][panel.adjusted_upper_key] = float(
                        np.quantile(defined, panel.primary_upper)
                    )
            metrics[metric] = {"mean": value, "blocks": blocks}
        contrasts[name] = metrics
    return {
        "arms": {
            arm: _metrics([forecasts[slate][arm][game] for slate, game in matched], outcomes)
            for arm in panel.arms
        },
        "contrasts": contrasts,
    }


def advancement(reports: dict, panel=SCHEDULE) -> dict:
    screens = {}
    for test in panel.feature_tests:
        policies = {}
        for policy, periods in reports.items():
            loss = periods["development"]["contrasts"][test]["log_loss"]
            policies[policy] = {
                "minimum_gain": loss["mean"] <= -MIN_GAIN,
                "nominal_upper_below_zero": loss["blocks"]["3"]["interval_95"][1] < 0,
            }
            if policy == "primary":
                policies[policy]["multiplicity_upper_below_zero"] = (
                    loss["blocks"]["3"][panel.adjusted_upper_key] < 0
                )
        screens[test] = {
            "policies": policies,
            "advance": all(all(criteria.values()) for criteria in policies.values()),
        }
    return screens


def evaluate(
    folder: Path, calendars: dict, score, *, draws: int = RESAMPLES, panel=SCHEDULE
) -> dict:
    _, files = verified_outer(folder, calendars, arms=panel.arms)
    path = folder / "outer_seal.json"
    write_record(path, {"snapshot": A06, "files": files})
    forecasts, _ = verified_outer(folder, calendars, read_json(path)["files"], arms=panel.arms)
    calendar = calendars["primary"]
    scores = {game: score(game) for keys in calendar.values() for game in keys}
    periods = defaultdict(list)
    for slate in sorted(calendar):
        year, _ = slate
        periods["development"].append(slate)
        periods[str(year)].append(slate)
        if year >= RECENT_START:
            periods["recent"].append(slate)
    weights = {
        period: {length: block_draws(slates, length, draws) for length in BLOCK_LENGTHS}
        for period, slates in periods.items()
        if period in ("development", "recent")
    }
    reports = {
        policy: {
            period: period_report(
                slates,
                calendar,
                saved,
                scores,
                weights.get(period, {}),
                adjust=(policy, period) == ("primary", "development"),
                panel=panel,
            )
            for period, slates in periods.items()
        }
        for policy, saved in forecasts.items()
    }
    return {
        "study": "retrospective",
        "evidence": "revised_only",
        "snapshot": A06,
        "policies": reports,
        "contrasts": panel.contrasts,
        "screens": advancement(reports, panel),
        "minimum_log_loss_gain": MIN_GAIN,
        "bootstrap": {
            "seed": BOOTSTRAP_SEED,
            "draws": draws,
            "weeks": list(BLOCK_LENGTHS),
            "primary_one_sided_percentile": panel.primary_upper,
            "feature_tests": len(panel.feature_tests),
        },
    }


def plot_reliability(folder: Path, report: dict, panel=SCHEDULE) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    styles = (
        ("Logistic comparator", "#285989", "o"),
        ("XGBoost comparator", "#a44720", "^"),
        ("Logistic + feature", "#27785f", "s"),
        ("XGBoost + feature", "#8c4d86", "D"),
    )
    for period, title in (("development", "2017–2023"), ("recent", "2022–2023")):
        fig = Figure(figsize=(10, 15))
        FigureCanvasAgg(fig)
        axes = fig.subplots(len(panel.parents), 2, sharex=True, sharey=True)
        fig.subplots_adjust(left=0.10, right=0.98, bottom=0.12, top=0.94, hspace=0.27)
        for group, axes_row in zip(panel.parents, axes, strict=True):
            for ax, (policy, periods) in zip(axes_row, report["policies"].items(), strict=True):
                ax.plot([0, 1], [0, 1], color="#9da7b3", linestyle="--", linewidth=1)
                arms = periods[period]["arms"]
                parent = panel.parents[group]
                names = (
                    f"logistic_{parent}",
                    f"xgboost_{parent}",
                    f"logistic_{group}",
                    f"xgboost_{group}",
                )
                for name, (label, color, marker) in zip(names, styles, strict=True):
                    bins = arms[name]["calibration"]
                    ax.plot(
                        [row["mean_probability"] if row["count"] else np.nan for row in bins],
                        [row["observed_rate"] if row["count"] else np.nan for row in bins],
                        label=label,
                        color=color,
                        marker=marker,
                        linewidth=1.4,
                    )
                timing = "Primary" if policy == "primary" else "One-week lag"
                ax.set(
                    title=f"{group.replace('_', ' ').capitalize()} · {timing}",
                    xlim=(0, 1),
                    ylim=(0, 1),
                )
                ax.grid(alpha=0.2)
        fig.supxlabel("Mean forecast home-win probability", y=0.08)
        fig.supylabel("Observed home-win frequency")
        fig.suptitle(f"A06 {panel.title} · {title}")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.025), ncols=2)
        with (folder / f"calibration-{period}.png").open("xb") as stream:
            fig.savefig(stream, format="png", dpi=150)
