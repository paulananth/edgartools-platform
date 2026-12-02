# Verify the current base before merging

Type: task
Status: resolved

## Scope

The merge gate checks the base branch's ancestry directly before merging the CI-checked PR head. GitHub's merge-state label alone does not prove that today's main is included. Preserve the worktree, match the exact head, and require the updated head's CI after a base update.

## Checklist

- [x] A clean merge-state label with a missing base commit updates the branch and waits for new-head CI; regression failed on the missing updated marker before the fix (2026-12-02 18:21 ET)
- [x] Failed/unreadable ancestry never authorizes merging; four failure/invalid-value cases pass (2026-12-02 18:21 ET)
- [x] Eight behavior checks, bash syntax and Standards/Spec/GoF review pass; requested Sonnet reviewer unavailable, inherited runtime used (2026-12-02 18:21 ET)
- [x] Learning → skill: none; current-main rule is already in CLAUDE.md (2026-12-02 18:21 ET)
