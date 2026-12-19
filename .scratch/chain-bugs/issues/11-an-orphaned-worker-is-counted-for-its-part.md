# 11. A worker whose driver is gone is counted for its part

Status: resolved

From ticket 10's review: a part's workers name no capture run, so they join their part as its driver's descendants. A
worker whose driver is gone (reparented to pid 1) then belongs to no part, and its memory is left out of `held_gb`,
`unreached_peaks` and `sampled_peak` for as long as it runs. A restart does not bring it back: the restarted part's driver
is a new process, and the old worker is not its descendant, so a restarted part beside a surviving old worker reads more
room than it has. Only the worker's `--work-run-id` could tie it to a part, and the scheduler keeps no work run for a part.

- [x] A part knows its workers by its capture run: the driver names its `--capture-run` on the command line of each run's worker, so the scheduler's existing match finds the worker with no lookup of work runs, in Bookkeeping or a log. Failed first: `test_a_worker_whose_driver_is_gone_is_counted_for_its_part_before_and_after_the_part_restarts`, on the plain and the forced load (`assert None == 2.0`: the part held nothing once its driver was gone) (2026-12-19 12:57 ET)
- [x] Proof on a disposable store: a company-facts delivery (55 documents, two workers), its driver killed while its run's worker ran. Read from the real process table: the part held 0.91 GB for the worker's 4 processes with the driver gone (the same listing without the worker's capture run: nothing); restarted beside it, 185 of 185 samples, taken every 2 s, held both trees; the restarted load finished the run, then found all 55 documents loaded (2026-12-19 12:57 ET)
- [x] Scope: all 132 subpipelines of `arks/finance/rules/load-jobs.finance.yaml` are at grain `run`. At grain `unit` a worker names no source, so it is found only as its driver's descendant; no scheduled load uses it (2026-12-19 12:57 ET)
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (load scheduling). Standards: the listing test passed on the old code (built from the driver's own command) and an unchecked patch (fixed); Spec: two stale docstrings (fixed), grain `unit` (scope above), the proof not yet in the ticket (above); GoF: leave it (2026-12-19 12:57 ET)
- [x] Tessl's finding on #2857: the test double kept its commands under the name the driver reads its worker count from, so the command under test carried a list as its count. The count is 2 and the command is checked to carry it. Failed first: that check on the old double (`assert ' --workers 2 ' in` the command) (2026-12-19 13:05 ET)
- [x] Review of the test fix: Standards, Spec and GoF on `reviewer`. Standards none; Spec: the command's prefix was not how a driver starts a worker (fixed); GoF: leave it (2026-12-19 13:05 ET)
- [x] Learning → skill: data-operations SKILL.md, "Load terminology" (2026-12-19 12:57 ET)
