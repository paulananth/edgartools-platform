# The merge watcher waits for the Tessl Reviewer and prints its findings

Status: resolved

The operator asked how to feed the Tessl Reviewer back to Claude without pasting it (2026-12-19), chose the automatic
way ("yes"), then asked to "update claude.md and skills". The Tessl Reviewer is an app check, not a workflow run, so
`merge_on_green.sh` merged without waiting for it and never read it.

- [x] `merge_on_green.sh` waits for the Tessl Reviewer check on the green head (at most `TESSL_WAIT_SECONDS`, default 900), merges, and prints `Tessl findings: N` and each top-level finding as `path:line: severity · verdict · title (replies: n)`. Failed first: `test_the_watcher_merges_only_once_tessl_has_finished_and_prints_its_findings` (`assert '' == '4'`: it merged without reading the check) and `test_a_tessl_still_running_after_the_wait_does_not_hold_the_merge` (2026-12-19 09:54 ET)
- [x] The wait is per head (a push during it starts the new head's own wait) and counts a reviewer run not yet registered as running; check runs and comments are read 100 a page. Failed first: `test_a_push_during_the_wait_makes_the_new_head_wait_for_its_own_review` with the unkeyed timer (`assert 1 > 1`: the new head was asked once). The test's stand-in `gh` applies the watcher's own `--jq` filters to GitHub-shaped data (another app's check, a person's comment, a reply) (2026-12-19 09:54 ET)
- [x] Proved against the stand-in only: the wait, the merge and the findings after it. Live: the findings reader on #2850 listed its 5 Tessl findings with path, line and title (two new, fixed on that PR); on #2849 it listed 1, which Tessl's reply marks addressed (2026-12-19 09:54 ET)
- [x] CLAUDE.md, Merging: weigh every finding the watcher prints, fix in a follow-up or answer its thread (2026-12-19 09:54 ET)
- [x] Review: Standards, Spec and GoF on `reviewer` (a dev script and rule text; "merging code" in the risk rule is MDM merging). GoF: the timer was keyed to no head (fixed). Standards: one page of check runs, an unregistered reviewer run, a stand-in that skipped the filters (fixed). Spec: the same, plus the docs for a merge without findings and for findings of earlier heads (fixed) (2026-12-19 09:54 ET)
- [x] Learning → skill: testing SKILL.md, watchers: the watcher's last lines are the Tessl findings to act on; CLAUDE.md, Merging (2026-12-19 09:54 ET)
