#!/usr/bin/env bash
# Stop before a commit or push that touches a file another runtime is changing.
#
# Compares the files this branch changes (committed since origin/main, staged,
# unstaged and untracked) with the files changed by:
#   - every open PR whose branch belongs to another runtime;
#   - every worktree of another runtime: its unmerged branch changes and its
#     uncommitted files.
# A branch is another runtime's when its prefix (before the first "/") differs
# from this branch's prefix. A file counts as changed on a branch only if it
# differs from origin/main now. A worktree whose branch still sits on the
# commit its PR merged, or behind it, holds only its uncommitted files: after a squash merge
# its commits look unmerged, and main may have changed their files since.
#
# It also fails on an ET stamp later than the clock in what this branch adds
# under .scratch/ (scripts/dev/future_stamps.py), and on a changed ticket marked
# resolved with an open part (scripts/dev/open_parts.py).
# The changed-doc guard validates changed source.yaml/quality.yaml, merge files
# and pipeline.yaml. It checks Dataset Contract identity and merge-rule versions
# without expanding unrelated source syntax. Source Extract files use their
# owner-specific tests; CI retains the full-tree Rules check.
#
# Exit 0: no overlap or changed-document guard failures. Exit 1: overlap, a future
# stamp, an unresolved ticket or a changed Rules document/identity refusal.
#
# Usage: bash scripts/dev/overlap_guard.sh  [--base origin/main]
set -euo pipefail

base="origin/main"
if [[ "${1:-}" == "--base" ]]; then base="$2"; fi

branch="$(git branch --show-current)"
if [[ -z "$branch" || "$branch" != */* ]]; then
  echo "overlap_guard: the current branch '$branch' has no runtime prefix (e.g. claude/<topic>)" >&2
  exit 1
fi
mine="${branch%%/*}"

python3 "$(dirname "$0")/future_stamps.py" "$base" || exit 1
python3 "$(dirname "$0")/open_parts.py" "$base" || exit 1

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Files a branch changes and that still differ from the base.
branch_files() {
  comm -12 <(git diff --name-only "$base...$1" | sort -u) \
           <(git diff --name-only "$base" "$1" | sort -u)
}

# Uncommitted files of a worktree (staged, unstaged, untracked).
dirty_files() {
  git -C "$1" status --porcelain --untracked-files=all | cut -c4- | sed 's/.* -> //' | sort -u
}

{ branch_files HEAD; dirty_files .; } | sort -u > "$tmp/mine"
if [[ ! -s "$tmp/mine" ]]; then
  echo "overlap_guard: this branch changes no files"
  exit 0
fi

if grep -qE '^(arks/[^/]+/)?(rules|sources)/' "$tmp/mine"; then
  python="${TEST_PYTHON:-.venv/bin/python}"
  if [[ -x "$python" ]]; then
    PYTHONPATH=. "$python" scripts/dev/rules_change_guard.py "$base" "$tmp/mine" \
      || { echo "overlap_guard: STOP. A changed Rules document is refused or changes protected identity (or the check could not run: a ModuleNotFoundError above means set TEST_PYTHON to a Python with the engine's dependencies, such as another worktree's .venv/bin/python)."; exit 1; }
  else
    echo "overlap_guard: rules changed, not checked: no $python (set TEST_PYTHON)" >&2
  fi
fi

: > "$tmp/theirs"   # lines: <file>\t<holder>

# Open PRs of other runtimes.
if command -v gh >/dev/null 2>&1; then
  gh pr list --state open --limit 100 --json number,headRefName,files \
    --jq '.[] | . as $pr | $pr.files[] | "\(.path)\tPR #\($pr.number) (\($pr.headRefName))"' \
    2>/dev/null | while IFS=$'\t' read -r path holder; do
      ref="${holder#*(}"; ref="${ref%)}"
      [[ "${ref%%/*}" == "$mine" ]] || printf '%s\t%s\n' "$path" "$holder"
    done >> "$tmp/theirs"
else
  echo "overlap_guard: gh is not installed; open PRs were not checked" >&2
  exit 1
fi

# Branch heads that a PR merged (lines: <branch>\t<commit>).
gh pr list --state merged --limit 300 --json headRefName,headRefOid \
  --jq '.[] | "\(.headRefName)\t\(.headRefOid)"' > "$tmp/merged" 2>/dev/null \
  || { echo "overlap_guard: merged PRs could not be listed; every worktree's branch is checked" >&2; : > "$tmp/merged"; }

# Worktrees of other runtimes.
git worktree list --porcelain | awk '/^worktree /{w=substr($0,10)} /^branch /{print w "\t" substr($0,19)}' \
  | while IFS=$'\t' read -r path ref; do
      [[ "$ref" == */* && "${ref%%/*}" != "$mine" ]] || continue
      head="$(git rev-parse "refs/heads/$ref")"
      merged_heads="$(awk -F'\t' -v r="$ref" '$1==r{print $2}' "$tmp/merged")"
      in_merged=no
      for m in $merged_heads; do
        # Merged when the branch sits on the merged head or behind it (a later
        # commit pushed to the PR from elsewhere was never pulled here).
        if git merge-base --is-ancestor "$head" "$m" 2>/dev/null; then in_merged=yes; break; fi
      done
      if [[ "$in_merged" == yes ]]; then
        dirty_files "$path"
      else
        { branch_files "$ref"; dirty_files "$path"; }
      fi | sort -u \
        | sed "s|\$|\tworktree $path ($ref)|"
    done >> "$tmp/theirs"

overlap="$(awk -F'\t' 'NR==FNR{m[$0]=1; next} ($1 in m){print "  " $1 "  <-  " $2}' "$tmp/mine" "$tmp/theirs" | sort -u)"
if [[ -n "$overlap" ]]; then
  echo "overlap_guard: STOP. These files are also being changed by another runtime:"
  echo "$overlap"
  echo "Ask the operator before committing or pushing."
  exit 1
fi
echo "overlap_guard: no overlap ($(wc -l < "$tmp/mine" | tr -d ' ') files checked against other runtimes)"
