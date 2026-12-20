"""Keep private notes out of the index and reachable Git history."""

import argparse
import subprocess
import sys
from pathlib import Path

PRIVATE_PATHS = (
    ":(glob,icase)**/private_notes",
    ":(glob,icase)**/private_notes/**",
    ":(glob,icase)**/PROJECT_UNDERSTANDING.md",
    ":(glob,icase)**/INTERVIEW_PREP.md",
    ":(glob,icase)**/DECISION_LOG.md",
)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def note_hashes() -> set[bytes]:
    # Without -w, hash-object computes an ID without storing file contents in Git.
    return {
        git("hash-object", "--no-filters", str(path)).strip()
        for path in Path("private_notes").rglob("*")
        if path.is_file() and not path.is_symlink()
    }


def check_index(notes: set[bytes]) -> None:
    if git("ls-files", "--", *PRIVATE_PATHS):
        sys.exit("Blocked: the Git index contains private notes. Unstage them first.")
    if notes and not notes.isdisjoint(git("ls-files", "--format=%(objectname)").splitlines()):
        sys.exit("Blocked: unstage the copy of a private note.")


def check_history(notes: set[bytes], *revisions: str) -> None:
    if git("rev-list", "--full-history", "-1", *revisions, "--", *PRIVATE_PATHS):
        sys.exit("Blocked: a private note path appears in Git history.")
    if notes:
        objects = git("rev-list", "--objects", "--no-object-names", *revisions)
        if not notes.isdisjoint(objects.splitlines()):
            sys.exit("Blocked: a copy of a private note appears in Git history.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="check the index only")
    mode.add_argument("--pre-push", action="store_true", help="inspect the refs Git supplies")
    args = parser.parse_args()
    notes = note_hashes()
    if args.pre_push:
        for update in sys.stdin:
            _, local_id, _, _ = update.split()
            if local_id.strip("0"):  # Deleting a ref sends no history.
                check_history(notes, local_id)
        return

    check_index(notes)
    if not args.staged:
        check_history(notes, "--all")
        print("Privacy check passed for the Git index and all local refs.")


if __name__ == "__main__":
    main()
