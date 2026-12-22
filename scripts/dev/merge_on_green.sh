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
# The Tessl Reviewer is advisory and an app check, not a workflow run: with CI green the watcher waits for it on the same
# head, at most TESSL_WAIT_SECONDS (default 900), then merges and prints its findings for the agent to weigh.
#
# After the merge it names each PR still open, so one that waited for this one is taken up, not forgotten.
#
# Exit 0: merged, or the PR was closed or merged by someone else.
# Exit 1: a run failed or was cancelled, or the PR conflicts with main. Exit 2: the deadline passed.
# Usage: bash scripts/dev/merge_on_green.sh <pr> [minutes, default 60]
# MERGE_POLL_SECONDS (default 60) sets the wait between rounds; the tests use 0.
set -euo pipefail

pr="$1"

# A gh that cannot run for a moment (an exec failure, the network) must not end the watcher: each call is tried five times, and a
# round whose reads still fail is skipped, so the next round reads again. The deadline is the only way out besides a verdict.
# Only the attempt that succeeds is printed: a failed attempt's partial pages never reach the reader.
gh() {
  local tries=0 out
  until out=$(command gh "$@"); do
    tries=$(( tries + 1 ))
    (( tries < 5 )) || return 1
    sleep "${MERGE_POLL_SECONDS:-60}"
  done
  [[ -z "$out" ]] || printf '%s\n' "$out"
}

# The Tessl Reviewer's findings, for the agent to weigh: each is a top-level review comment (a reply in its thread is a
# later round saying it still applies). Printed as path:line, its first line, and the replies in its thread.
tessl_findings() {
  local pages found
  pages=$(gh api "repos/{owner}/{repo}/pulls/$pr/comments?per_page=100" --paginate --slurp) || { echo "Tessl findings: could not be read"; return 0; }
  found=$(jq -r --arg who "$TESSL_LOGIN" '
    [add // [] | .[] | select(.user.login == $who)] as $all
    | $all[] | select(.in_reply_to_id == null) | . as $c
    | "\(.path):\(.line // .original_line): \(.body | split("\n")[0] | gsub("\\*\\*"; ""))"
      + " (replies: \([$all[] | select(.in_reply_to_id == $c.id)] | length))"' <<<"$pages") || { echo "Tessl findings: could not be read"; return 0; }
  echo "Tessl findings: $(grep -c . <<<"$found" || true)"
  [[ -n "$found" ]] && echo "$found"
  return 0
}

TESSL_LOGIN="tessl-reviewer[bot]"  # the app's own account, matched whole: a person's account of a like name is not the reviewer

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
  # Every page of the head's check runs; a read that fails counts as not finished, so the wait still ends it.
  # Its run on this head says whether it reviewed: a run that could not (its credits spent, say) completes with another title.
  run=$(gh api "repos/{owner}/{repo}/commits/$head/check-runs?per_page=100" --paginate --slurp \
          | jq -c '[.[].check_runs[] | select(.app.slug == "tessl-reviewer")] | first // {status: "not started"}') || run='{"status": "unread"}'
  tessl=$(jq -r .status <<<"$run")
  if [[ "$tessl" != completed ]]; then  # not started yet counts as running: the reviewer registers after CI can go green
    if [[ "${green_head:-}" != "$head" ]]; then green_head=$head; green_since=$(date +%s); fi  # each head waits for its own
    if (( $(date +%s) - green_since < ${TESSL_WAIT_SECONDS:-900} )); then continue; fi
    echo "Tessl Reviewer $tessl after ${TESSL_WAIT_SECONDS:-900} s: merging without its findings of ${head:0:8}"
  fi
  gh pr merge "$pr" --squash --match-head-commit "$head" || continue
  echo "merged ${head:0:8}"
  gh pr list --state open --limit 1000 --json number,title,createdAt,mergeable -q ".[] | select(.number != $pr)
    | \"still open: PR \\(.number), since \\(.createdAt[0:10]), \\(.mergeable): \\(.title)\"" || echo "still open: could not be read"
  if [[ "$tessl" != completed ]]; then
    echo "Tessl findings: not read, its review of ${head:0:8} had not finished"
  elif jq -e '.output.title // "" | test("completed .*review")' <<<"$run" >/dev/null; then
    tessl_findings
  else
    echo "Tessl did not review ${head:0:8}: $(jq -r '[.output.title, .output.summary] | map(select(. != null)) | join(": ")' <<<"$run")"
  fi
  exit 0
done
echo "deadline passed"
exit 2
