"""Durable records for local P01 retrospective development."""

import json
import platform
import re
import sqlite3
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from .audit_inputs import YEARS
from .p01 import A06, OUTER_START, CandidateInputs, CoverageError, FeatureKey, FeatureRow
from .p01_logistic import SETTINGS, fit_logistic
from .p01_selection import PENALTIES, AnnualSelection, Groups, P01Study, Predictions, Trial
from .timing import POLICIES

DDL = Path("sql/local/p01_runs.sql")
TABLES = ("p01_runs", "p01_records", "p01_failures")


def _json(value) -> str:
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _predictions(rows: Predictions) -> list[dict]:
    return [
        {
            "game_id": key.game_id,
            "cutoff_utc": key.cutoff_utc,
            "home_win_probability": probability,
        }
        for key, probability in rows
    ]


def _trial(payload: dict) -> Trial:
    return Trial(
        Groups(**payload["groups"]),
        payload["penalty"],
        payload["pooled_loss"],
        tuple(payload["season_losses"]),
    )


@contextmanager
def _write(db: sqlite3.Connection):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


class P01Run:
    """Fit and record P01 on caller-supplied audited inputs and a dedicated SQLite file."""

    def __init__(
        self,
        db: sqlite3.Connection,
        run_id: str,
        code_revision: str,
        candidate: CandidateInputs,
        features: Mapping[FeatureKey, FeatureRow],
    ):
        if not run_id.strip() or re.fullmatch(r"[0-9a-f]{40}", code_revision) is None:
            raise ValueError("Require a run ID and the full Git revision.")
        if candidate.version not in (A06, "synthetic"):
            raise ValueError("P01 runs require verified A06 or a synthetic fixture.")
        if db.in_transaction:
            raise ValueError("Use a dedicated P01 records connection outside a transaction.")
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE name IN ('snapshot','play_versions')"
        ).fetchone():
            raise ValueError("Keep P01 run records separate from inputs, outcomes and replay.")
        self.db = db
        self.run_id = run_id
        self.candidate = candidate
        self.features = features
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        db.executescript(DDL.read_text())
        for table in TABLES:
            for action in ("UPDATE", "DELETE"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS prevent_{action}_{table}
                    BEFORE {action} ON {table}
                    BEGIN SELECT RAISE(ABORT, 'Append-only P01 records'); END""")
        metadata = _json(
            {
                "study": "P01 retrospective",
                "dataset": "A06" if candidate.version == A06 else "synthetic",
                "snapshot": candidate.version,
                "code_revision": code_revision,
                "timing": {"cutoff_hours": 24, "extra_weeks_by_policy": POLICIES},
                "learner": {
                    "model": "LogisticRegression",
                    "settings": SETTINGS,
                    "inverse_l2_grid": PENALTIES,
                    "seed": None,
                },
                "environment": {
                    "python": platform.python_version(),
                    "platform": platform.platform(),
                    "sqlite": sqlite3.sqlite_version,
                    **{
                        name: version(name)
                        for name in (
                            "scikit-learn",
                            "numpy",
                            "scipy",
                            "joblib",
                            "threadpoolctl",
                        )
                    },
                },
            }
        )
        with _write(db):
            prior = db.execute(
                "SELECT metadata_json FROM p01_runs WHERE run_id=?", (run_id,)
            ).fetchone()
            if prior is None:
                db.execute(
                    "INSERT INTO p01_runs VALUES (?,?,?)", (run_id, _utc_now(), metadata)
                )
            elif prior[0] != metadata:
                raise ValueError("Conflicting P01 run metadata. Use a new run ID.")

    def select(self, policy: str, season: int) -> AnnualSelection:
        """Run and freeze annual choices for one policy, including rejected trials."""
        self._scope(policy, season)
        with self._operation("selection", policy, season):
            selection = self._study(policy).select(season)
            self._record("selection", policy, season, asdict(selection))
        return selection

    def forecast(self, policy: str, season: int, week: int) -> dict[str, Predictions]:
        """Read the frozen choices and store a complete week's predictions together."""
        self._scope(policy, season)
        if not 1 <= week <= 18:
            raise ValueError("Forecast week is outside the regular-season calendar.")
        with self._operation("outer_predictions", policy, season, week):
            raw = self.db.execute(
                """SELECT payload_json FROM p01_records
                   WHERE run_id=? AND kind='selection' AND policy=? AND season=?""",
                (self.run_id, policy, season),
            ).fetchone()
            if raw is None:
                raise CoverageError("Record annual selection before outer forecasting.")
            payload = json.loads(raw[0])
            selection = AnnualSelection(
                payload["snapshot"],
                payload["policy"],
                payload["season"],
                payload["cutoff_utc"],
                tuple((arm, _trial(trial)) for arm, trial in payload["arms"]),
                tuple(_trial(trial) for trial in payload["trials"]),
            )
            forecasts = self._study(policy).forecast(selection, week)
            self._record(
                "outer_predictions",
                policy,
                season,
                {arm: _predictions(rows) for arm, rows in forecasts.items()},
                week=week,
            )
        return forecasts

    @staticmethod
    def _scope(policy: str, season: int) -> None:
        if policy not in POLICIES or season not in YEARS or season < OUTER_START:
            raise ValueError("Policy or season is outside the approved P01 outer calendar.")

    def _study(self, policy: str) -> P01Study:
        return P01Study(self.candidate, self.features, policy, fit_logistic, records=self)

    @contextmanager
    def _operation(self, operation: str, policy: str, season: int, week: int = 0):
        try:
            yield
        except Exception as error:
            try:
                with _write(self.db):
                    self.db.execute(
                        """INSERT INTO p01_failures
                           (run_id,operation,policy,season,week,recorded_at_utc,error_type,message)
                           VALUES (?,?,?,?,?,?,?,?)""",
                        (
                            self.run_id,
                            operation,
                            policy,
                            season,
                            week,
                            _utc_now(),
                            type(error).__name__,
                            str(error),
                        ),
                    )
            except sqlite3.Error as log_error:
                error.add_note(f"Could not write the P01 failure record: {log_error}")
            raise

    def _fold(
        self,
        policy: str,
        season: int,
        week: int,
        targets: tuple[FeatureRow, ...],
        training: tuple[FeatureRow, ...],
    ) -> None:
        self._record(
            "fold",
            policy,
            season,
            {
                "cutoff_utc": targets[0].key.cutoff_utc,
                "targets": [row.key.game_id for row in targets],
                "training": [[row.key.game_id, row.key.cutoff_utc] for row in training],
                "fallbacks": {
                    row.key.game_id: row.fallbacks for row in targets if row.fallbacks
                },
            },
            week=week,
        )

    def _inner_predictions(
        self,
        policy: str,
        season: int,
        groups: Groups,
        c: float,
        predictions: Mapping[int, Predictions],
    ) -> None:
        self._record(
            "inner_predictions",
            policy,
            season,
            {year: _predictions(rows) for year, rows in predictions.items()},
            candidate=_json(asdict(groups)),
            c=c,
        )

    def _record(
        self,
        kind: str,
        policy: str,
        season: int,
        payload: dict,
        *,
        week: int = 0,
        candidate: str = "",
        c: float = 0.0,
    ) -> None:
        encoded = _json(payload)
        key = (self.run_id, kind, policy, season, week, candidate, c)
        with _write(self.db):
            if kind == "fold":
                other = self.db.execute(
                    """SELECT payload_json FROM p01_records
                       WHERE run_id=? AND kind='fold' AND policy<>? AND season=? AND week=?""",
                    (self.run_id, policy, season, week),
                ).fetchone()
                if other is not None:
                    other_fold = json.loads(other[0])
                    if any(
                        other_fold[field] != payload[field]
                        for field in ("targets", "cutoff_utc")
                    ):
                        raise CoverageError(
                            f"Option C target or cutoff mismatch for {season} W{week}."
                        )
            prior = self.db.execute(
                """SELECT payload_json FROM p01_records
                   WHERE (run_id,kind,policy,season,week,candidate,c)=(?,?,?,?,?,?,?)""",
                key,
            ).fetchone()
            if prior is None:
                self.db.execute(
                    "INSERT INTO p01_records VALUES (?,?,?,?,?,?,?,?,?)",
                    (*key, _utc_now(), encoded),
                )
            elif prior[0] != encoded:
                raise ValueError(f"Conflicting P01 {kind} retry for {policy} {season} W{week}.")
