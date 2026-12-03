#!/usr/bin/env python3
"""Record the answers a change shifts: run every test that compares with an answer file and rewrite only the answers that differ.

    uv run --no-sync python scripts/dev/record_answers.py [pytest paths]

A test names its answer file through `tests/support/recorded.py`. With no path, every test that imports it runs.
Prints `recorded <file>: <key>` for each answer it changed and `nothing changed` when the answers already hold. Read the
printed keys before committing: a recorded answer is a decision that the new result is right.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def answer_tests() -> list[str]:
    return sorted(str(path.relative_to(ROOT)) for path in (ROOT / "tests").rglob("test_*.py")
                  if "from tests.support import recorded" in path.read_text())


def main(argv: list[str]) -> int:
    paths = argv or answer_tests()
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", *paths], cwd=ROOT,
                         env={**os.environ, "RECORD_ANSWERS": "1"}, capture_output=True, text=True)
    changed = [match.group(0) for match in re.finditer(r"recorded \S+\.json: .+", run.stdout)]
    print("\n".join(changed))
    if run.returncode:
        print("the run failed; answers recorded before it are listed above", run.stdout[-2000:], run.stderr[-1000:], sep="\n")
    elif not changed:
        print("nothing changed")
    return run.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
