"""A file about to be made in a platform checkout is asked, once, what a rebuild would lose or hold twice; an edit and a test are not."""

import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "skills" / "data-platform" / "scripts" / "ask_of_a_new_thing.py"


def asked(path: Path) -> str:
    done = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_input": {"file_path": str(path)}}),
                          capture_output=True, text=True, check=True)
    return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout else ""


def test_only_a_new_file_of_a_checkout_is_asked(tmp_path):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "skills" / "data-platform").mkdir(parents=True)
    (repo / "skills" / "data-platform" / "SKILL.md").write_text("the platform's checkout\n")
    (repo / "held.yaml").write_text("a: 1\n")
    assert "rebuilt from nothing" in asked(repo / "rules" / "new.yaml")
    assert asked(repo / "held.yaml") == ""
    assert asked(repo / "tests" / "test_new.py") == ""
    assert asked(repo / ".scratch" / "issues" / "1.md") == ""
    assert asked(tmp_path / "outside.txt") == ""
