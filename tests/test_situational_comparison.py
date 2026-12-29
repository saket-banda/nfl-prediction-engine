"""Check incremental situational comparisons with synthetic features and results."""

import numpy as np
import pytest

from nfl_prediction_engine import situational_comparison as situational
from nfl_prediction_engine.baseline import write_record
from nfl_prediction_engine.p01 import A06, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_selection import BASE, Groups
from nfl_prediction_engine.schedule_evaluation import evaluate
from nfl_prediction_engine.situational_comparison import PANEL, situational_designs
from nfl_prediction_engine.xgboost_controls import read_json


def test_focal_history_check_compares_utc_instants(tmp_path, monkeypatch):
    reference = tmp_path / "verified"
    cutoff = "2011-09-08T00:30:00+00:00"
    write_record(reference / "status.json", {"status": "finished"})
    write_record(
        reference / "primary/focal_histories/2011-W01.json",
        {
            "games": {},
            "policy": "primary",
            "cutoff_utc": cutoff,
        },
    )
    monkeypatch.setattr(situational, "SCHEDULE_REFERENCE", reference)
    key = FeatureKey(A06, "primary", "game", "2011-09-08T00:30:00Z")
    row = FeatureRow(key, {}, ())
    monkeypatch.setattr(
        situational, "checked_feature_week", lambda *args, **kwargs: ({key: row}, [])
    )
    timing = [{"policy": "primary", "season": 2011, "week": 1, "cutoff_utc": cutoff}]
    assert situational.prepare_features(None, timing, tmp_path / "success", "primary") == {
        key: row
    }
    key = FeatureKey(A06, "primary", "game", "2011-09-08T00:31:00Z")
    with pytest.raises(CoverageError, match="cutoff differs"):
        situational.prepare_features(None, timing, tmp_path / "failure", "primary")


def test_products_use_pregame_parent_columns_and_mask_fallbacks_after_scaling():
    cols = Groups(family="pass", first_down=True).columns
    left = "home_pass_offense_early_delta"
    right = "away_pass_defense_early_delta"
    constant = "away_pass_offense_early_delta"
    product = f"{left}_x_{right}"

    def row(game, a, b, flags=(), fixed=2):
        key = FeatureKey(A06, "primary", game, "2022-09-01T00:00:00Z")
        values = dict.fromkeys(cols + Groups(family="run", first_down=True).columns, 0)
        return FeatureRow(key, values | {left: a, right: b, constant: fixed}, flags)

    train = (row("a", 1, 2), row("b", 3, 6))
    targets = (row("valid", 5, 10, fixed=9), row("sparse", 0, 10, (left,)))
    matrices = situational_designs((targets, train, (0, 1)))
    early, _ = matrices["early_passing"]
    matchup, record = matrices["matchup_passing"]
    first, first_record = matrices["first_passing"]
    assert set(matrices) == set(PANEL.parents)
    assert np.array_equal(matchup.targets[:, : early.targets.shape[1]], early.targets)
    assert np.array_equal(first.training[:, : early.training.shape[1]], early.training)
    assert first_record["columns"][: len(BASE)] == list(BASE)
    assert record["columns"][-2] == product
    np.testing.assert_array_equal(matchup.targets[:, -2:], [[9, 0], [0, 0]])
    assert record["masked_target_products"][product] == 1


def test_joint_scoring_uses_the_parent_and_verifies_cohort_before_outcomes(tmp_path):
    cutoff = "2022-09-01T00:00:00Z"
    keys = {"a": cutoff, "b": cutoff}
    calendars = dict.fromkeys(("primary", "sensitivity"), {(2022, 1): keys})
    for policy in calendars:
        write_record(
            tmp_path / policy / "outer_predictions/2022-W01.json",
            {
                "snapshot": A06,
                "season": 2022,
                "week": 1,
                "policy": policy,
                "target_cutoffs": keys,
                "arms": {
                    arm: {"a": 0.55, "b": 0.45}
                    if arm.endswith("_B")
                    else {"a": 0.8, "b": 0.2}
                    if "_early_" in arm
                    else {"a": 0.7, "b": 0.3}
                    for arm in PANEL.arms
                },
            },
        )

    def outcome(game):
        assert (tmp_path / "outer_seal.json").is_file()
        return (14, 0) if game == "a" else (0, 14)

    result = evaluate(tmp_path, calendars, outcome, draws=20, panel=PANEL)
    estimates = result["policies"]["primary"]["development"]["contrasts"]
    assert len(result["screens"]) == 12
    assert result["bootstrap"]["primary_one_sided_percentile"] == pytest.approx(1 - 0.05 / 12)
    assert estimates["logistic_first_passing"]["log_loss"]["mean"] > 0
    assert estimates["raw_logistic_first_passing"]["log_loss"]["mean"] < 0
    assert estimates["interaction_first_passing"]["log_loss"]["mean"] == 0
    path = tmp_path / "sensitivity/outer_predictions/2022-W01.json"
    data = read_json(path)
    del data["arms"]["logistic_early_passing"]
    path.unlink()
    write_record(path, data)
    with pytest.raises(CoverageError, match="Invalid persisted forecast cohort"):
        evaluate(tmp_path, calendars, lambda _: pytest.fail("Opened outcomes"), panel=PANEL)
