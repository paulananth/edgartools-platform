# A failed step is fixed and restarted without being asked

Status: in progress

Operator, 2026-12-22: "i should not tell you to restart the failed job it mus be a skill".

- [x] The rule: a subpipeline given up on is fixed and restarted in the turn that sees it, never on request
  (`production-support`, pointed at from `HOSTED-LOADS.md`) (2026-12-22 22:24 ET; architecture tests)
- [x] The script: `infra/load-pipeline/load-when-free.sh` waits until `load.sh` can start and runs it under a new run
  label; with no arguments every subpipeline loads its new files and the finish runs (2026-12-22 22:28 ET;
  `test_a_load_waits_until_it_can_start.py`, 2 passed). Review: restarting only the given-up names would skip the
  finish and pass them out of their waits' order; loading every subpipeline does neither
- [x] Operator, 2026-12-22: "why still 4 lanes": the next load is one load of every subpipeline, so its lanes stay full
  while anything is ready (2026-12-22 22:28 ET; the waits are the jobs file's)
- [ ] ~~Cleanup after a failed run before the next one starts~~ deferred: `load.sh` cleans only a finished load, so a
  waiting load cannot overlap a failed run's end
- [x] Run `local-20261222`: `company-facts-part-8` loads in the next load (2026-12-23 05:37 ET): run `local-20261222-2`, 249 documents loaded
- [x] A restart after a rules fix reads the fix (2026-12-22 23:04 ET): `company-facts-part-8` failed again on the fixed image,
  because the load finishes the run left open under the old rules first. That run held no item, delivery or lease and
  was closed with `bookkeeping abandon`; `production-support` holds the step
- [x] Learning → skill (2026-12-22 22:24 ET): `production-support`, "A subpipeline given up on is restarted without being asked"
- [x] Learning → skill, second (2026-12-22 23:04 ET): `production-support`, "A fix to the rules needs the failed run closed first"
