"""Exercise real Git hooks using synthetic notes and a local, temporary remote."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = (
    "private_notes/PROJECT_UNDERSTANDING.md",
    "private_notes/INTERVIEW_PREP.md",
    "private_notes/DECISION_LOG.md",
)


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = folder / "work"
        self.repo.mkdir()
        self.remote = str(folder / "remote.git")
        self.git("init", "--initial-branch=main")
        self.git("init", "--bare", self.remote)
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "core.hooksPath", ".githooks")
        for path in (
            ".gitignore",
            ".githooks/pre-commit",
            ".githooks/pre-push",
            "scripts/check_privacy.py",
        ):
            (self.repo / path).parent.mkdir(exist_ok=True)
            shutil.copy2(ROOT / path, self.repo / path)
        (self.repo / "private_notes").mkdir()
        for path in NOTES:
            (self.repo / path).write_text(f"Synthetic test fixture for {path}\n")
        self.git("add", ".gitignore", ".githooks", "scripts")
        self.git("commit", "-m", "Install safeguards")

    def git(self, *args, expect_failure=False):
        # Never inherit an outer Git hook's working tree or index.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        result = subprocess.run(
            ["git", *args], cwd=self.repo, env=env, capture_output=True, text=True
        )
        self.assertEqual(result.returncode != 0, expect_failure, result)
        if expect_failure:
            self.assertIn("Blocked:", result.stderr)
        return result.stdout.strip()

    def test_notes_are_ignored_and_clean_push_succeeds(self):
        self.assertCountEqual(self.git("check-ignore", *NOTES).splitlines(), NOTES)
        self.git("push", self.remote, "main")
        self.assertIn(self.git("rev-parse", "HEAD"), self.git("ls-remote", self.remote))

    def test_commit_rejects_force_added_note(self):
        before = self.git("rev-parse", "HEAD")
        self.git("add", "-f", NOTES[0])
        self.git("commit", "-m", "Accidental note", expect_failure=True)
        self.assertEqual(self.git("rev-parse", "HEAD"), before)

    def test_rejects_renamed_copy_outside_notes(self):
        shutil.copyfile(self.repo / NOTES[2], self.repo / "copy.md")
        self.git("add", "copy.md")
        self.git("commit", "-m", "Unexpected copy", expect_failure=True)
        self.git("commit", "--no-verify", "-m", "Unexpected copy")
        self.git("push", self.remote, "main", expect_failure=True)
        self.assertEqual(self.git("ls-remote", self.remote), "")

    def test_rejects_moved_note_even_if_original_is_gone(self):
        (self.repo / "docs").mkdir()
        moved = Path("docs") / Path(NOTES[0]).name
        (self.repo / NOTES[0]).rename(self.repo / moved)
        self.git("add", str(moved))
        self.git("commit", "-m", "Moved notes", expect_failure=True)
        self.git("commit", "--no-verify", "-m", "Moved notes")
        self.git("push", self.remote, "main", expect_failure=True)
        self.assertEqual(self.git("ls-remote", self.remote), "")

    def test_push_rejects_note_even_after_deletion(self):
        # Simulate a commit made in another clone without the commit hook.
        path = "private_notes/draft.md"
        (self.repo / path).write_text("Test-only draft")
        self.git("add", "-f", path)
        self.git("commit", "--no-verify", "-m", "Accidental note")
        self.git("rm", path)
        self.git("commit", "-m", "Remove note")
        self.git("push", self.remote, "main", expect_failure=True)
        self.assertEqual(self.git("ls-remote", self.remote), "")
