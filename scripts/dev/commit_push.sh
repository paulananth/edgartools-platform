#!/usr/bin/env bash
# Stamp, guard, commit and push in one step, so a failed guard cannot be walked past.
#
# Never type a time in a ticket: write {{now}} and this script puts the clock's ET time there
# (scripts/dev/future_stamps.py --stamp). It then stages everything in the worktree (new files too: one worktree per
# ticket), runs the
# overlap guard, and only when the guard exits 0 does it commit the message file and push. Any failure stops it.
#
# Usage: bash scripts/dev/commit_push.sh <commit-message-file>
set -euo pipefail

message="${1:?usage: commit_push.sh <commit-message-file>}"
here="$(dirname "$0")"

# Do this before stamping or staging: reusing a branch after its PR is closed
# can push commits that have no open review.
branch="$(git branch --show-current)"
if [[ -z "$branch" ]]; then
  echo "commit_push: STOP. Cannot determine the current branch; no files were stamped or staged." >&2
  exit 1
fi

if ! closed_prs="$(gh pr list --state all --head "$branch" --limit 1000 --json number,state \
  --jq '.[] | select(.state == "CLOSED" or .state == "MERGED") | "#\(.number) (\(.state))"')"; then
  echo "commit_push: STOP. Could not check GitHub PR state for '$branch'; no files were stamped or staged." >&2
  exit 1
fi

if [[ -n "$closed_prs" ]]; then
  printf "commit_push: STOP. Branch '%s' already has closed PR(s):\n%s\n" "$branch" "$closed_prs" >&2
  echo "Create a fresh branch for follow-up work; no files were stamped or staged." >&2
  exit 1
fi

# A branch behind origin/main makes a PR that conflicts or is stale, and GitHub starts no CI on a conflicting PR.
# Check before anything is stamped or staged.
if ! git fetch -q origin main; then
  echo "commit_push: STOP. Could not fetch origin/main; no files were stamped or staged." >&2
  exit 1
fi
if ! git merge-base --is-ancestor origin/main HEAD; then
  echo "commit_push: STOP. Branch '$branch' is behind origin/main. Run 'git rebase origin/main', resolve any conflict, then run this again; no files were stamped or staged." >&2
  exit 1
fi

uv run --no-project python "$here/future_stamps.py" --stamp
git add -A
# A stash or merge that did not apply cleanly leaves markers in the files, and they commit like any other line.
staged="$(git diff --cached -U0)"  # not piped: a grep that stops early breaks the pipe, and the check would read as passed
if grep -qE '^\+(<<<<<<<|>>>>>>>)( |$)' <<<"$staged"; then
  echo "commit_push: STOP. A staged file holds a merge marker; resolve the conflict, then run this again. Nothing was committed." >&2
  exit 1
fi
python3 "$here/../../skills/data-platform/scripts/ask_of_a_new_thing.py" --staged
bash "$here/overlap_guard.sh"
git commit -q -F "$message"
# --force-with-lease: a branch rebased onto main after an earlier push is not a fast-forward; the lease still refuses to
# overwrite a remote commit this clone has not seen (a normal commit is an ordinary push).
git fetch -q origin "$branch" 2>/dev/null || true
git push -q -u --force-with-lease origin HEAD
