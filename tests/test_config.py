"""Check that unsafe edits and accidental protocol changes are visible."""

import unittest
from pathlib import Path

from nfl_prediction_engine.config import load_draft, validate_draft

CONFIG = Path(__file__).resolve().parents[1] / "config/project.toml"


class DraftTests(unittest.TestCase):
    def test_repository_draft_loads(self):
        settings = load_draft(CONFIG)
        self.assertEqual(settings["status"], "draft")
        self.assertGreater(settings["forecast"]["hours_before_week_opener"], 0)

    def test_seed_can_change_during_review(self):
        settings = load_draft(CONFIG)
        settings["evaluation"]["seed"] = 0
        validate_draft(settings)

    def test_invalid_edits_fail(self):
        edits = [
            (None, "status", "approved"),
            (None, "study", "mixed"),
            (None, "evaluation", {}),
            ("forecast", "timezone", "local"),
            ("forecast", "ties", "discard"),
            ("forecast", "hours_before_week_opener", -1),
            ("forecast", "hours_before_week_opener", 12),
            ("evaluation", "split", "shuffled"),
            ("evaluation", "holdout_seasons", 0),
            ("evaluation", "holdout_seasons", 1),
            ("evaluation", "last_season", 2026),
            ("evaluation", "first_season", 2026),
            ("evaluation", "last_season", True),
            ("evaluation", "seed", True),
            ("evaluation", "train", True),
        ]
        for section, field, value in edits:
            with self.subTest(field=field):
                settings = load_draft(CONFIG)
                table = settings[section] if section else settings
                table[field] = value
                with self.assertRaises(ValueError):
                    validate_draft(settings)
