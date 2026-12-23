#!/usr/bin/env python3
"""Ask of each new file what a rebuild would lose or hold twice. It only asks: nothing is refused.

As a Claude Code PreToolUse hook on Write it reads the call from standard input. With `--staged` it names the files a commit
adds, which covers a file made by a shell command and every other runtime (`scripts/dev/commit_push.sh` runs it).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUESTION = ("If everything were rebuilt from nothing, is there a fact that would be lost, or one held in two places? "
            "(skills/data-platform/SKILL.md, \"Before anything new is created\")")
NOT_ASKED = ("tests", ".scratch")  # a test and a ticket hold no fact of the platform


def checkout_of(path: Path) -> Path | None:
    folder = next((each for each in path.parents if each.is_dir()), None)
    if folder is None:
        return None
    found = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(found.stdout.strip()) if found.returncode == 0 else None


def main(argv: list[str]) -> int:
    if argv == ["--staged"]:
        added = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=A", "--", ".",
                                *(f":(exclude){each}" for each in NOT_ASKED)], capture_output=True, text=True, check=True)
        if added.stdout:
            print(f"New in this commit:\n{added.stdout}{QUESTION}", file=sys.stderr)
        return 0
    path = Path(json.load(sys.stdin).get("tool_input", {}).get("file_path") or "")
    if not path.is_absolute() or path.exists():
        return 0
    top = checkout_of(path)
    if top is None or not (top / "skills" / "data-platform" / "SKILL.md").is_file() or path.resolve().relative_to(top.resolve()).parts[0] in NOT_ASKED:
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "additionalContext": f"You are about to create {path.name}. {QUESTION}"}}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
