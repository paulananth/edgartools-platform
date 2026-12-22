"""The merge watcher waits for the Tessl Reviewer on the green head, merges, and prints its findings. A stand-in `gh`
answers each call; the Tessl reads get GitHub-shaped pages, as `--paginate --slurp` gives them, and the watcher's own jq
filters run on them, so the filters are what is tested. A stand-in `date` reads a clock the stand-in `gh` moves, so every
wait is counted in reads, never in real time. Invented PR, commits and findings."""
import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts/dev/merge_on_green.sh"

# Two Tessl findings, Tessl's reply in the first one's thread (on the second page), a person's comment, and a person whose
# account name begins like the reviewer's: neither is a finding.
COMMENTS = [
    {"id": 1, "in_reply_to_id": None, "user": {"login": "tessl-reviewer[bot]"}, "path": "ward.py", "line": 12,
     "body": "**Major · Should fix · A discharge skips the ward**\n\nAt ward.py:12 the discharge ..."},
    {"id": 2, "in_reply_to_id": None, "user": {"login": "tessl-reviewer[bot]"}, "path": "SKILL.md", "line": None,
     "original_line": 4, "body": "**Minor · Advisory · A heading names no ward**\n\nThe heading ..."},
    {"id": 3, "in_reply_to_id": 1, "user": {"login": "tessl-reviewer[bot]"}, "path": "ward.py", "line": 12,
     "body": "Still applies. See the existing thread."},
    {"id": 4, "in_reply_to_id": None, "user": {"login": "a-person"}, "path": "ward.py", "line": 3, "body": "**Looks fine**"},
    {"id": 5, "in_reply_to_id": None, "user": {"login": "tessl-reviewer-fan"}, "path": "ward.py", "line": 5,
     "body": "**Major · Should fix · Not the reviewer**"},
]
PAGES = [COMMENTS[:2], COMMENTS[2:]]

FAKE_GH = r"""#!/usr/bin/env bash
state="$GH_STATE"
# As gh gives them: with --paginate --slurp one array of pages; with --paginate alone each page on its own; else page one.
pages() {
  if [[ " $* " == *" --paginate "* && " $* " == *" --slurp "* ]]; then cat
  elif [[ " $* " == *" --paginate "* ]]; then jq -c '.[]'
  else jq -c '.[0]'; fi
}
tick() { echo $(( $(cat "$state/clock" 2>/dev/null || echo 0) + $1 )) > "$state/clock"; }
count() { local n=$(( $(cat "$state/$1" 2>/dev/null || echo 0) + 1 )); echo $n > "$state/$1"; echo $n; }
case "$*" in
  *"--json state "*) echo OPEN ;;
  *"--json headRefOid"*)
    n=$(count heads)
    if (( n <= ${FIRST_HEAD_READS:-1000000} )); then echo c0ffee1234; else
      (( n == ${FIRST_HEAD_READS:-0} + 1 )) && tick "${PUSH_AFTER:-0}"; echo beef5678; fi ;;
  *"--json mergeStateStatus"*) echo CLEAN ;;
  *"--json baseRefName"*) echo main ;;
  "run list"*) printf 'CI\tcompleted\tsuccess\n' ;;
  *"/compare/"*) echo 0 ;;
  *"/check-runs"*)
    n=$(count checks)
    tick 1  # each look at the reviewer takes one second of the stand-in clock
    [[ "$*" == *beef5678* ]] && echo x >> "$state/second_head_checks"
    if (( n <= ${TESSL_ABSENT_FOR:-0} )); then tessl=""
    elif (( n > ${TESSL_RUNNING_FOR:-0} )); then
      tessl=',{"app": {"slug": "tessl-reviewer"}, "status": "completed", "output": {"title": "'"${TESSL_TITLE:-Tessl Reviewer completed an advisory review}"'", "summary": "The ward is out of credits."}}'
    else tessl=',{"app": {"slug": "tessl-reviewer"}, "status": "in_progress"}'; fi
    [[ -n "${TESSL_READ_FAILS:-}" ]] && exit 1
    echo "[{\"check_runs\": [{\"app\": {\"slug\": \"github-actions\"}, \"status\": \"in_progress\"}]}, {\"check_runs\": [${tessl#,}]}]" | pages "$@" ;;
  "pr merge"*) cat "$state/checks" > "$state/merged_after" ;;
  *"/pulls/"*"/comments"*)
    if [[ -n "${COMMENTS_FAIL_ONCE:-}" && ! -e "$state/comments_failed" ]]; then
      touch "$state/comments_failed"; echo '[[{"id": 1'; exit 1; fi  # one page out, then the read fails
    pages "$@" < "$state/comments.json" ;;
  "pr list --state open"*)
    want=""; while (( $# )); do [[ "$1" == -q ]] && want="$2"; shift; done
    echo "${OPEN_PRS:-[]}" | jq -r "$want" ;;
  *) echo "unexpected: $*" >&2; exit 9 ;;
esac
"""


def watch(tmp_path, wait_seconds, **more):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(FAKE_GH)
    (bin_dir / "gh").chmod(0o755)
    (bin_dir / "date").write_text('#!/bin/sh\necho $(( 1000000 + $(cat "$GH_STATE/clock" 2>/dev/null || echo 0) ))\n')
    (bin_dir / "date").chmod(0o755)
    (tmp_path / "comments.json").write_text(json.dumps(PAGES))
    env = os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}", "GH_STATE": str(tmp_path), "MERGE_POLL_SECONDS": "0",
                        "TESSL_WAIT_SECONDS": str(wait_seconds), **{key: str(value) for key, value in more.items()}}
    return subprocess.run(["bash", str(SCRIPT), "4242", "1"], env=env, capture_output=True, text=True, timeout=60)


def test_the_watcher_merges_only_once_tessl_has_finished_and_prints_its_findings(tmp_path):
    result = watch(tmp_path, wait_seconds=900, TESSL_RUNNING_FOR=3)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "merged_after").read_text().strip() == "4"
    assert result.stdout.splitlines()[-3:] == [
        "Tessl findings: 2",
        "ward.py:12: Major · Should fix · A discharge skips the ward (replies: 1)",
        "SKILL.md:4: Minor · Advisory · A heading names no ward (replies: 0)"]


def test_a_tessl_run_not_yet_registered_is_waited_for(tmp_path):
    result = watch(tmp_path, wait_seconds=900, TESSL_ABSENT_FOR=3)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "merged_after").read_text().strip() == "4"


def test_a_tessl_still_running_after_the_wait_does_not_hold_the_merge(tmp_path):
    result = watch(tmp_path, wait_seconds=0, TESSL_RUNNING_FOR=1000)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-3:] == ["Tessl Reviewer in_progress after 0 s: merging without its findings of c0ffee12",
                                               "merged c0ffee12", "Tessl findings: not read, its review of c0ffee12 had not finished"]


def test_a_push_during_the_wait_makes_the_new_head_wait_for_its_own_review(tmp_path):
    # The first head is read once, at the start of its 3 s wait, so it cannot merge; the push lands 4 s later on the stand-in
    # clock, past that wait. The new head must wait its own 3 s, asking the reviewer again and again, not merge at its first look.
    result = watch(tmp_path, wait_seconds=3, TESSL_RUNNING_FOR=1000, FIRST_HEAD_READS=1, PUSH_AFTER=4)
    assert result.returncode == 0, result.stderr
    assert "merged beef5678" in result.stdout
    assert len((tmp_path / "second_head_checks").read_text().split()) > 1


def test_a_tessl_read_that_keeps_failing_counts_as_unfinished_and_the_wait_ends_it(tmp_path):
    result = watch(tmp_path, wait_seconds=0, TESSL_READ_FAILS=1)
    assert result.returncode == 0, result.stderr
    assert "Tessl Reviewer unread after 0 s: merging without its findings of c0ffee12" in result.stdout


def test_a_read_that_fails_after_a_page_is_retried_and_only_the_retry_is_read(tmp_path):
    result = watch(tmp_path, wait_seconds=900, COMMENTS_FAIL_ONCE=1)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-3:] == [
        "Tessl findings: 2",
        "ward.py:12: Major · Should fix · A discharge skips the ward (replies: 1)",
        "SKILL.md:4: Minor · Advisory · A heading names no ward (replies: 0)"]



def test_a_tessl_run_that_could_not_review_is_named_never_counted_as_no_findings(tmp_path):
    # Its line comments are an earlier head's: the run on the merged head is what says whether this one was reviewed.
    result = watch(tmp_path, wait_seconds=900, TESSL_TITLE="Tessl Reviewer needs credits")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "Tessl did not review c0ffee12: Tessl Reviewer needs credits: The ward is out of credits."
    assert "Tessl findings" not in result.stdout


def test_a_merge_names_each_pr_still_open_so_none_is_forgotten(tmp_path):
    still = [{"number": 4242, "title": "The merged one", "createdAt": "2026-12-01T09:00:00Z", "mergeable": "UNKNOWN"},
             {"number": 17, "title": "Beds are counted", "createdAt": "2026-11-30T09:00:00Z", "mergeable": "CONFLICTING"}]
    result = watch(tmp_path, wait_seconds=900, OPEN_PRS=json.dumps(still))
    assert result.returncode == 0, result.stderr
    assert [line for line in result.stdout.splitlines() if line.startswith("still open")] == [
        "still open: PR 17, since 2026-11-30, CONFLICTING: Beds are counted"]
