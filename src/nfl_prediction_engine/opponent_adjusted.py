"""Compare opponent-adjusted point margins with frozen Model B on A06."""

from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from statistics import mean

from .baseline import POLICY, write_record
from .p01 import (
    A06,
    LOOKBACK,
    OUTER_START,
    CandidateInputs,
    CoverageError,
    FeatureRow,
    checked_feature_week,
)
from .p01_logistic import fit_logistic
from .p01_scoring import Calendar
from .p01_selection import P01Study
from .team_form_comparison import history_digest, run_cli, run_team_form
from .timing import paired_report

APPROVAL = "9c24b18fd054f36ac4eb35612dd9460e9e8a151a"
OUTPUT = Path("artifacts/opponent_adjusted")
ARM = "Opponent_adjusted"
CORRECTIONS = (0.5, 1.0)
SHRINKAGE_GAMES = 4


@dataclass(frozen=True)
class Fixture:
    season: int
    week: int
    kickoff_utc: str
    cutoff_utc: str
    home: str
    away: str

    @property
    def slate(self) -> tuple[int, int]:
        return self.season, self.week

    def opponent(self, team: str) -> str:
        if team == self.home:
            return self.away
        if team == self.away:
            return self.home
        raise CoverageError(f"{team} did not participate in the selected historical game.")


class OpponentStrength:
    """Estimate a prior opponent's strength from raw margins before that matchup."""

    def __init__(self, candidate: CandidateInputs):
        self.candidate = candidate
        self.fixtures = {
            game: Fixture(*details)
            for game, *details in candidate.inputs.execute(
                """SELECT game_id,season,week,kickoff_utc,cutoff_utc,home_franchise,away_franchise
                   FROM targets"""
            )
        }
        self.histories = cache(candidate.history)
        self.strength = cache(self._strength)
        self.evidence: dict[str, dict] = {}

    def _strength(self, source_game: str, opponent: str) -> float:
        source = self.fixtures[source_game]
        source.opponent(opponent)  # Verify that the requested franchise played this matchup.
        history = self.histories(POLICY, *source.slate).get(opponent, ())
        games = [game for game, _, _ in history]
        if len(set(games)) != len(games) or len(games) > LOOKBACK:
            raise CoverageError(f"Invalid opponent history for {source_game} and {opponent}.")
        margin_sum = 0
        for game in games:
            fixture = self.fixtures[game]
            if fixture.slate >= source.slate or fixture.kickoff_utc >= source.cutoff_utc:
                raise CoverageError(
                    f"History game {game} is ineligible for source {source_game}."
                )
            fixture.opponent(opponent)
            home, away = self.candidate.score(game)
            margin_sum += home - away if fixture.home == opponent else away - home
        strength = margin_sum / (len(games) + SHRINKAGE_GAMES)
        entry = self.evidence.setdefault(
            source_game, {"source_cutoff_utc": source.cutoff_utc, "opponents": {}}
        )
        entry["opponents"][opponent] = {"games": games, "strength": strength}
        return strength

    def adjustments(self, row: FeatureRow, expected: dict) -> tuple[dict, dict]:
        target = self.fixtures[row.key.game_id]
        if target.cutoff_utc != row.key.cutoff_utc:
            raise CoverageError(f"Feature cutoff differs from target {row.key.game_id}.")
        adjustment = {}
        applied = {}
        for side, team in (("home", target.home), ("away", target.away)):
            focal_games = expected[side]
            if len(focal_games) != LOOKBACK or len(set(focal_games)) != LOOKBACK:
                raise CoverageError(
                    f"Incomplete focal history for {team} in {row.key.game_id}."
                )
            strengths = []
            actual = []
            for game in focal_games:
                source = self.fixtures[game]
                if source.slate >= target.slate or source.kickoff_utc >= target.cutoff_utc:
                    raise CoverageError(
                        f"Focal game {game} is ineligible for {row.key.game_id}."
                    )
                strengths.append(self.strength(game, source.opponent(team)))
                actual.append(game)
            adjustment[f"{side}_point_margin"] = mean(strengths)
            applied[side] = actual
        return adjustment, applied


def adjusted_features(row: FeatureRow, adjustment: dict, correction: float) -> FeatureRow:
    values = dict(row.values)
    for column, strength in adjustment.items():
        values[column] += correction * strength
    return replace(row, values=values)


def prepare_studies(inputs, results, folder: Path) -> tuple[dict[float, P01Study], Calendar]:
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    opponent = OpponentStrength(candidate)
    features = {correction: {} for correction in CORRECTIONS}
    calendar: Calendar = {}
    for week in timing:
        year, number = week["season"], week["week"]
        if week["policy"] != POLICY or year <= 2010:
            continue
        focal = {}
        baseline, errors = checked_feature_week(candidate, week, histories=focal)
        if errors:
            raise CoverageError(f"Unweighted B coverage failed: {errors[:5]}")
        actual = {}
        for key, row in baseline.items():
            adjustment, actual[key.game_id] = opponent.adjustments(row, focal[key.game_id])
            for correction, values in features.items():
                values[key] = adjusted_features(row, adjustment, correction)
        baseline_digest = history_digest(focal)
        adjusted_digest = history_digest(actual)
        if baseline_digest != adjusted_digest:
            raise CoverageError(f"Focal history differs from Model B for {year} W{number}.")
        write_record(
            folder / "feature_histories" / f"{year}-W{number:02}.json",
            {
                "B": baseline_digest,
                "adjusted": adjusted_digest,
                "cutoff_utc": week["cutoff_utc"],
            },
        )
        if year >= OUTER_START - 3:
            calendar[year, number] = {key.game_id: key.cutoff_utc for key in baseline}

    write_record(folder / "opponent_histories.json", {"sources": opponent.evidence})
    studies = {
        correction: P01Study(candidate, rows, POLICY, fit_logistic)
        for correction, rows in features.items()
    }
    return studies, calendar


def run_opponent_adjusted(run_id: str, revision: str, folder: Path) -> None:
    run_team_form(
        run_id,
        revision,
        folder,
        arm=ARM,
        approval=APPROVAL,
        prepare=prepare_studies,
        setting_name="correction",
        setting_params={
            "corrections": ",".join(map(str, CORRECTIONS)),
            "opponent_history_games": LOOKBACK,
            "shrinkage_games": SHRINKAGE_GAMES,
        },
    )


def main() -> None:
    run_cli(run_opponent_adjusted, OUTPUT, __doc__)


if __name__ == "__main__":
    main()
