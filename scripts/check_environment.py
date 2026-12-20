"""Check the local reference environment without connecting to any services."""

import os
import platform
import subprocess
import sys
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    expected = (root / ".python-version").read_text().strip()
    if sys.prefix == sys.base_prefix or platform.python_version() != expected:
        sys.exit(f"Use a Python {expected} virtual environment for the reference setup.")
    package = find_spec("nfl_prediction_engine")
    source = root / "src/nfl_prediction_engine/__init__.py"
    if not package or not package.origin or Path(package.origin).resolve() != source:
        sys.exit("Run 'make install' to use this checkout's Python package.")
    print(f"Python {expected}, pytest {version('pytest')}, Ruff {version('ruff')}")

    for name in ("pre-commit", "pre-push"):
        path = subprocess.check_output(
            ["git", "rev-parse", "--git-path", f"hooks/{name}"], cwd=root, text=True
        ).strip()
        hook = root / path
        if hook.resolve() != (root / ".githooks" / name).resolve() or not os.access(
            hook, os.X_OK
        ):
            sys.exit(f"Could not verify the repository's {name} hook. See README.md.")
    print("Local package and both Git privacy hooks verified.")


if __name__ == "__main__":
    main()
