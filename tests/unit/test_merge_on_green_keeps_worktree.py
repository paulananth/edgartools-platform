"""merge_on_green.sh merges and leaves the worktree and branch alone (operator, 2026-11-03)."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/dev/merge_on_green.sh"

# A gh that says the PR is open, its CI passed, and the merge worked.
FAKE_GH = """#!/usr/bin/env bash
case "$*" in
  "pr view 7 --json state"*) echo OPEN ;;
  "pr view 7 --json headRefOid"*) echo 0123456789abcdef ;;
  "pr view 7 --json mergeStateStatus"*) echo CLEAN ;;
  "pr view 7 --json headRefName"*) echo claude/topic ;;
  "pr view 7 --json baseRefName"*) echo main ;;
  "api repos/"*"/compare/"*) echo 0 ;;
  "run list"*) printf 'unit\\tcompleted\\tsuccess\\n' ;;
  "pr merge"*) ;;
  *) echo "unexpected gh $*" >&2; exit 9 ;;
esac
"""


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def run_script(tmp_path, branch, dirty=False, fake_gh=FAKE_GH):
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    git(main, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
    work = tmp_path / "work"
    git(main, "worktree", "add", "-q", str(work), "-b", branch)
    if dirty:
        (work / "unsaved.txt").write_text("not committed")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(fake_gh)
    gh.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "MERGE_POLL_SECONDS": "0"}
    done = subprocess.run(["bash", str(SCRIPT), "7", "1"], cwd=work, env=env, capture_output=True, text=True, timeout=15)
    branches = subprocess.run(["git", "branch", "--list", branch], cwd=main, capture_output=True, text=True).stdout
    return done, work, branches


def test_the_merged_prs_worktree_and_branch_are_kept(tmp_path):
    done, work, branches = run_script(tmp_path, "claude/topic")
    assert done.returncode == 0, done.stderr
    assert "merged" in done.stdout
    assert work.exists()
    assert "claude/topic" in branches


def test_a_worktree_with_unsaved_files_is_kept(tmp_path):
    done, work, branches = run_script(tmp_path, "claude/topic", dirty=True)
    assert done.returncode == 0, done.stderr
    assert (work / "unsaved.txt").exists()


def test_a_gh_that_cannot_run_for_a_moment_does_not_end_the_watcher(tmp_path):
    """The watcher died three times on `gh: cannot execute: required file not found`; it now retries and still merges."""
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f'#!/usr/bin/env bash\ncount=$(cat "{tmp_path}/n" 2>/dev/null || echo 0); echo $((count + 1)) > "{tmp_path}/n"\n'
                  '[ "$count" -ge 3 ] || { echo "gh: cannot execute: required file not found" >&2; exit 127; }\n'
                  + FAKE_GH.split("\n", 1)[1])
    gh.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "MERGE_POLL_SECONDS": "0"}
    done = subprocess.run(["bash", str(SCRIPT), "7", "1"], cwd=main, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "merged" in done.stdout


def test_a_clean_merge_state_with_a_missing_base_commit_waits_for_updated_head_ci(tmp_path):
    fake = '''#!/usr/bin/env bash
case "$*" in
  "pr view 7 --json state"*) echo OPEN ;;
  "pr view 7 --json headRefOid"*) if [[ -f updated ]]; then echo newhead; else echo oldhead; fi ;;
  "pr view 7 --json mergeStateStatus"*) echo CLEAN ;;
  "pr view 7 --json baseRefName"*) echo main ;;
  "run list --commit oldhead"*) printf 'unit\\tcompleted\\tsuccess\\n' ;;
  "run list --commit newhead"*)
    if [[ -f waited ]]; then printf 'unit\\tcompleted\\tsuccess\\n'; touch green;
    else printf 'unit\\tin_progress\\t\\n'; touch waited; fi ;;
  "api repos/"*"/compare/"*) if [[ -f updated ]]; then echo 0; else echo 1; fi ;;
  "pr update-branch 7"*) touch updated ;;
  "pr merge 7 --squash --match-head-commit oldhead") touch stale_merge ;;
  "pr merge 7 --squash --match-head-commit newhead") touch merged; [[ -f green ]] || touch premature ;;
  *) echo "unexpected gh $*" >&2; exit 9 ;;
esac
'''
    done, work, _ = run_script(tmp_path, "codex/topic", fake_gh=fake)
    assert done.returncode == 0, done.stderr
    assert (work / "updated").exists()
    assert (work / "green").exists()
    assert (work / "merged").exists()
    assert not (work / "premature").exists()
    assert not (work / "stale_merge").exists()


@pytest.mark.parametrize("answer", ["echo null", "echo -1", "echo unreadable", "exit 1"])
def test_an_unverified_base_never_authorizes_a_merge(tmp_path, answer):
    fake = FAKE_GH.replace('echo OPEN ;;', 'if [[ -f compared ]]; then echo CLOSED; else echo OPEN; fi ;;')
    fake = fake.replace('echo 0 ;;', f'touch compared; {answer} ;;')
    fake = fake.replace('"pr merge"*) ;;', '"pr merge"*) touch merged ;;')
    done, work, _ = run_script(tmp_path, "codex/topic", fake_gh=fake)
    assert done.returncode == 0, done.stderr
    assert (work / "compared").exists()
    assert not (work / "merged").exists()
