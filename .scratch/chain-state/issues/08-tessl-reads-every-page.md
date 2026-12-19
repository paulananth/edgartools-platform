# The merge watcher reads every page of the Tessl Reviewer, and only the reviewer

Status: resolved

The watcher's first own report (#2852's merge, 2026-12-19) listed five Tessl findings on it; each holds and is fixed here,
as CLAUDE.md's Merging rule asks.

- [x] A Tessl read that keeps failing counts as unfinished, so the wait ends it; it held the merge to the deadline. Failed first: `test_a_tessl_read_that_keeps_failing_counts_as_unfinished_and_the_wait_ends_it` (`deadline passed`, exit 2) (2026-12-19 11:59 ET)
- [x] The check runs and the comments are read on every page (`--paginate --slurp`, filtered once with `jq`), so a reply on another page is counted and a later page's check run is seen. The stand-in gives GitHub's first page only without `--paginate`; with the flag dropped, `test_the_watcher_merges_only_once_tessl_has_finished_and_prints_its_findings` and two others fail (exit 2: the reviewer's run, on page 2, is never seen) (2026-12-19 11:59 ET)
- [x] Only the reviewer's own account, `tessl-reviewer[bot]` matched whole, is the reviewer; `tessl-reviewer-fan` is not. Failed first: `test_the_watcher_merges_only_once_tessl_has_finished_and_prints_its_findings` on main's prefix match (three findings, the person's among them) (2026-12-19 11:59 ET)
- [x] The new-head test reads the first head once, so it cannot merge before the simulated push on a slow machine; with the per-head reset removed it fails (`assert 1 > 1`) (2026-12-19 11:59 ET)
- [x] The watcher's report on #2853 (one finding): ticket 10's orphaned-worker deferral names its destination, the new ticket 11 (2026-12-19 11:59 ET)
- [x] Live: the findings reader listed #2850's 6 findings from every page (2026-12-19 11:59 ET)
- [x] Review: Standards, Spec and GoF on `reviewer` (a dev script; "merging code" in the risk rule is MDM merging). GoF leave it; Spec and Standards: the stand-in returned every page without `--paginate` (fixed), the `Bot` clause guarded nothing (removed), failing-first tests named here (2026-12-19 11:59 ET)
- [x] Learning → skill: none (2026-12-19 11:59 ET)
