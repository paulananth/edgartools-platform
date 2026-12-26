"""The commit script refuses a staged merge-conflict marker: a stash that did not apply cleanly leaves them in the files."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def repository(tmp_path):
    def git(*args, at=tmp_path / "work"):
        return subprocess.run(["git", "-C", str(at), *args], check=True, capture_output=True, text=True).stdout

    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(tmp_path / "origin")], check=True)
    subprocess.run(["git", "clone", "-q", str(tmp_path / "origin"), str(tmp_path / "work")], check=True, capture_output=True)
    work = tmp_path / "work"
    for name, value in (("user.email", "a@example.com"), ("user.name", "A")):
        git("config", name, value)
    (work / "scripts/dev").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/dev/commit_push.sh", work / "scripts/dev/commit_push.sh")
    (work / "scripts/dev/overlap_guard.sh").write_text("exit 0\n")
    (work / "skills/data-platform/scripts").mkdir(parents=True)
    (work / "skills/data-platform/scripts/ask_of_a_new_thing.py").write_text("")
    git("add", "-A")
    git("commit", "-qm", "start")
    git("push", "-qu", "origin", "HEAD:main")
    git("checkout", "-qb", "claude/topic")
    tools = tmp_path / "tools"  # no pull request host and no stamper in a test
    tools.mkdir()
    for name in ("gh", "uv"):
        (tools / name).write_text("#!/bin/sh\nexit 0\n")
        (tools / name).chmod(0o755)
    (tmp_path / "message").write_text("A change\n")

    def commit():
        return subprocess.run(["bash", "scripts/dev/commit_push.sh", str(tmp_path / "message")], cwd=work, capture_output=True,
                              text=True, env={**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"})

    return work, git, commit


def test_a_marker_left_by_a_conflict_stops_the_commit(repository):
    work, git, commit = repository
    (work / "notes.md").write_text("<<<<<<< Updated upstream\none\n=======\ntwo\n>>>>>>> Stashed changes\n")
    ran = commit()
    assert ran.returncode != 0 and "merge marker" in ran.stderr, ran.stderr
    assert git("log", "--oneline").count("\n") == 1


def test_a_file_without_markers_is_committed_and_pushed(repository):
    work, git, commit = repository
    (work / "notes.md").write_text("Seven equals signs under a heading are not a conflict\n=======\n")
    ran = commit()
    assert ran.returncode == 0, ran.stderr
    assert git("log", "--oneline", "origin/claude/topic").count("\n") == 2


@pytest.mark.parametrize("marker", ["<<<<<<< HEAD", ">>>>>>>"])
def test_a_marker_at_the_head_of_a_large_change_is_found(repository, marker):
    work, git, commit = repository
    (work / "notes.md").write_text(marker + "\n" + "an ordinary line of a long file\n" * 40000)
    assert commit().returncode != 0
