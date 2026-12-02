#!/usr/bin/env bash
# Merge a PR only when every CI run of its current head commit has passed.
#
# Reads the head commit each round, and counts only the workflow runs of that
# commit: right after a push, `gh pr checks` still lists the previous commit's
# green checks, so a watcher reading them would merge code CI had not run. The merge names the head it saw
# (--match-head-commit), so a push in between makes GitHub refuse it.
# A base that moved is updated, and the new head waits for its own CI. A PR that conflicts with main gets no CI at
# all (GitHub starts none), so it stops at once with exit 1 instead of waiting out its deadline: rebase, then push again.
#
# After the merge it leaves the worktree and branch alone (operator, 2026-11-03:
# "you should not be removing worktree dont do it"). A worktree removed under the
# calling shell leaves it in a deleted folder, and the watcher would report exit 1
# on a merge that worked.
#
# Exit 0: merged, or the PR was closed or merged by someone else.
# Exit 1: a run failed or was cancelled, or the PR conflicts with main. Exit 2: the deadline passed.
# Usage: bash scripts/dev/merge_on_green.sh <pr> [minutes, default 60]
# MERGE_POLL_SECONDS (default 60) sets the wait between rounds; the tests use 0.
set -euo pipefail

pr="$1"

# A gh that cannot run for a moment (an exec failure, the network) must not end the watcher: each call is tried five times, and a
# round whose reads still fail is skipped, so the next round reads again. The deadline is the only way out besides a verdict.
gh() {
  local tries=0
  until command gh "$@"; do
    tries=$(( tries + 1 ))
    (( tries < 5 )) || return 1
    sleep "${MERGE_POLL_SECONDS:-60}"
  done
}

deadline=$(( $(date +%s) + ${2:-60} * 60 ))

while (( $(date +%s) < deadline )); do
  sleep "${MERGE_POLL_SECONDS:-60}"
  state=$(gh pr view "$pr" --json state -q .state) || continue
  if [[ "$state" != OPEN ]]; then echo "PR $pr is $state"; exit 0; fi
  head=$(gh pr view "$pr" --json headRefOid -q .headRefOid) || continue
  merge_state=$(gh pr view "$pr" --json mergeStateStatus -q .mergeStateStatus) || continue
  if [[ "$merge_state" == DIRTY ]]; then
    echo "PR $pr conflicts with main, so GitHub starts no CI: git rebase origin/main, resolve, push with --force-with-lease, then watch again"
    exit 1
  fi
  runs=$(gh run list --commit "$head" --json status,conclusion,name \
           -q '.[] | .name + "\t" + .status + "\t" + (.conclusion // "")') || continue
  [[ -z "$runs" ]] && continue                      # CI not started on this head yet
  if awk -F'\t' '$2 != "completed" {found = 1} END {exit !found}' <<<"$runs"; then continue; fi
  failed=$(awk -F'\t' '$3 !~ /^(success|skipped|neutral)$/' <<<"$runs")
  if [[ -n "$failed" ]]; then echo "CI failed on ${head:0:8}:"; echo "$failed"; exit 1; fi
  base=$(gh pr view "$pr" --json baseRefName -q .baseRefName) || continue
  behind=$(gh api "repos/{owner}/{repo}/compare/$base...$head" --jq .behind_by) || continue
  if [[ ! "$behind" =~ ^[0-9]+$ ]]; then
    echo "Could not verify the current base; waiting"
    continue
  fi
  if (( behind > 0 )); then
    gh pr update-branch "$pr" >/dev/null && echo "base moved: updated, waiting for CI again"
    continue
  fi
  gh pr merge "$pr" --squash --match-head-commit "$head" || continue
  echo "merged ${head:0:8}"
  exit 0
done
echo "deadline passed"
exit 2
