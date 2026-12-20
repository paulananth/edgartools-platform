# 07. An interrupted `up` leaves no gateway running

Status: resolved

The Tessl Reviewer's finding on #2850, read by the merge watcher (2026-12-19): an `up` that ends before it records the
process it started (an interrupt, an exit while waiting) left that process running with no record, which `stop` and
`check` then treat as another service.

- [x] However `up` ends before the record is written (an interrupt, a stop signal, an exit), the process it started is stopped. Failed first: `test_an_up_stopped_before_it_records_the_gateway_leaves_nothing_running`, main fails both cases (`AssertionError: the stand-in gateway was left running after SIGINT` and `after SIGTERM`); live, main's `up` interrupted 1 s after litellm started left 1 listener and 1 litellm process with no record, the fixed `up` left 0 and 0. Restored, `check --container` PASS in both containers (2026-12-19 11:59 ET)
- [x] A stop signal ends `up` as an interrupt does: Python's default SIGTERM action ends the process without running any cleanup. Failed first: the same test's SIGTERM case on the first fix (`left running after SIGTERM`) (2026-12-19 12:02 ET)
- [x] The launch is inside the guard, and the record is written after it, so a gateway already recorded is never halted by a later error (2026-12-19 12:02 ET)
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (process control). Spec: SIGTERM uncovered, a window before the guard, a recorded gateway halted by a later error (all fixed); Standards: no unit test (added); GoF: leave it (2026-12-19 12:02 ET)
- [x] A stop that lands while the process is starting stops it too: a stop raised inside `Popen`, after the child started and before `up` held it, left the child running (CI on #2881 failed the SIGTERM case once). A stop is now only noted where it lands, and `up` acts on it once it holds the process. Failed first: `test_a_stop_that_lands_while_the_process_starts_stops_it`, both cases (`the stand-in was left running`); 34 pass, the stop tests 10 runs in a row (2026-12-20 16:03 ET)
- [x] A stop that lands while the process is recorded stops it and removes its record, never reported up: review on `risky-reviewer` (Standards, Spec, GoF) found a stop after `wait`'s last look was swallowed. Failed first: `test_a_stop_that_lands_while_the_process_is_recorded_stops_it`, both cases (`DID NOT RAISE SystemExit`); 36 pass on 5 runs (2026-12-20 16:07 ET)
- [x] Learning → skill: none (2026-12-19 12:02 ET)
