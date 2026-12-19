# The merge watcher reads only a successful attempt, and its test runs on a stand-in clock

Status: resolved

The watcher's report on #2854's merge (2026-12-19) listed four Tessl findings; each holds and is fixed here, as CLAUDE.md's
Merging rule asks.

- [x] A read retried after a failure prints only the attempt that succeeded: a failed attempt's partial page no longer reaches `jq`. Failed first: `test_a_read_that_fails_after_a_page_is_retried_and_only_the_retry_is_read` on main's wrapper (its last three lines are not the two findings) (2026-12-19 12:11 ET)
- [x] The stand-in `gh` gives pages as `gh` does: one array with `--paginate --slurp`, each page on its own with `--paginate` alone, page one without either. With `--slurp` dropped from both reads, four tests fail; the `--paginate`-alone shape is reached only by such a broken read, which is its purpose (2026-12-19 12:11 ET)
- [x] The head-change test counts its waits on a stand-in clock the stand-in `gh` moves (one second a look at the reviewer, four for the push), so no real-time margin decides it. With the per-head reset removed, `test_a_push_during_the_wait_makes_the_new_head_wait_for_its_own_review` fails (`assert 1 > 1`: the new head merged at its first look) (2026-12-19 12:11 ET)
- [x] Ticket 11 states that a restart does not bring an orphaned worker back into its part, and its proof covers a restarted part beside a surviving worker (2026-12-19 12:11 ET)
- [x] Review: Standards, Spec and GoF on `reviewer` (a dev script and its test). Standards: the per-head part named no assertion (named); Spec: the `--paginate`-alone shape is reached by no correct read (kept: it is what a broken read meets); GoF: leave it (2026-12-19 12:11 ET)
- [x] Learning → skill: none (2026-12-19 12:11 ET)
