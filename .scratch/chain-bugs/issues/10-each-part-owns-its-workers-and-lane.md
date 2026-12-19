# 10. Each part of one source and target owns its workers, and each outside load holds a lane

Status: resolved

The Tessl Reviewer's two declined findings on the scheduler change (ticket 09), forwarded by the operator ("is this
fixed", then "yes" to fixing them, 2026-12-19). They were deferred while one source and target ran one part at a time;
the company-facts parts state `concurrent: true` and run together, so both can occur in a real load:

- `is_load_process` let a process naming no `--capture-run` match every run. A run's workers name the source, target
  and work run, not the capture run, so each of two running parts claimed both parts' workers: moving one part could
  signal the other's workers, and memory and CPU readings added the two.
- `external_loads` gave a set of (source, target), so two outside loads of one pair held one lane.

- [x] With a subpipeline's runs, only a process naming one of them seeds its set; a worker naming none joins by parentage. Failed first: `test_a_worker_naming_no_capture_run_belongs_only_to_the_part_that_started_it` (`assert [100, 101, 102, 202] == [100, 101, 102]`: part r1 claimed r2's worker 202) (2026-12-19 11:44 ET)
- [x] `outside_loads` names each outside load by source, target and capture run (a `uv run` wrapper and its own process are one); the scheduler counts each as a lane. Failed first: `test_each_outside_load_of_one_source_and_target_holds_its_own_lane` (`no attribute 'outside_loads'`); the 58 contract tests that import the load scripts pass (2026-12-19 11:44 ET)
- [x] Proof on a disposable store: two company-facts deliveries (52 and 57 documents) loaded at once as capture runs r1 and r2, two workers each, both done; sampled every 3 s from the real process table, 74 samples with both running: no process in both parts' sets, no descendant of a part's driver missing from its set, up to 6 processes a part, 146 sightings of workers naming no capture run, each in its own part's set (2026-12-19 11:44 ET)
- [x] The status board reads each running part's `--workers` from its own driver (`load_workers` with the part's runs); it read the first driver of the pair for both. Read against the code; the existing `load_workers(..., runs={'r1'}) == 2` test holds the function (2026-12-19 11:44 ET)
- [ ] ~~A worker whose driver is gone (reparented to pid 1) is counted for its part~~ deferred to 11-an-orphaned-worker-is-counted-for-its-part: it names no capture run, so only its work run could tie it to a part, which the scheduler does not keep for a part; its memory is left out of `held_gb` until the part is restarted
- [x] The data-operations skill says a part's workers are its driver's descendants and each outside load holds a lane (2026-12-19 11:44 ET)
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (load scheduling). Standards none; GoF leave it; Spec: the status board's worker count (fixed) and an orphaned worker (deferred above) (2026-12-19 11:44 ET)
- [x] Learning → skill: data-operations SKILL.md, "Load terminology", the paragraph on one source and target (2026-12-19 11:44 ET)
