# The agent adjusts a running load's lanes and workers; the image decides no scaling

Status: claimed
Type: task

Operator, 2026-11-30: "It must adjust the load based on CPU and db"; "You need to be able to adjust lanes and workers
with out rebuild"; "The auto scaling must not be in the image the agent must be able to adjust the lanes and workers"; "Scaling up is a
priority scale down must have valid reason make it part of the skills".

The load's controller moved workers by rules built into the image: the task's memory and CPU, lock waiters, and a fixed
database limit. It did not read the database's CPU, and a change of any rule or limit needed a build.

Pre-code consult (`gof-refactor-reviewer`'s judgement): no pattern; one value (`Limits`) with one reader, and the
choosing of moves goes.

## Checklist
- [x] Limits (database workers, a step's workers, paused lanes, drain) are read while the load runs from one AWS parameter; a value that cannot be read or is refused leaves the last good one. Verified: `tests/unit/test_load_limits.py`, `test_a_refused_or_unreadable_value_keeps_the_last_limits_and_each_new_version_is_said_once` (2026-11-30 14:40 ET).
- [x] The image moves a step only to a stated count, at a bundle boundary, never a one-document or one-bundle step; it raises or lowers nothing by itself; the memory check before a start stays. Verified: `test_nothing_is_moved_that_no_limit_changes_whatever_the_machine_reads` and its neighbours; the scaling and its tests are removed (2026-11-30 14:40 ET).
- [x] A paused lane starts no step; drain starts no step and the load ends. Verified: `test_a_paused_lanes_step_waits_until_it_is_resumed_and_a_drain_stops_it_unstarted` (2026-11-30 14:40 ET).
- [x] A script outside the image reads database and task CPU and sets the limits. Verified: `load_scale.py`; its three readings read the live load `aws-20261130-force` at 14:39 ET: database 15% idle, 28% disk wait, 12 workers against 8, so it would set 6 (2026-11-30 14:40 ET).
- [ ] Terraform: the parameter (its value kept across deploys) and the task role's read of it.
- [x] Runbook and skills state this design. Verified: HOSTED-LOADS "Adjusting a running load", data-operations, init.md (2026-11-30 14:40 ET).
- [x] Up first, down only for a reason: the script lowers only after two busy readings and every lowering needs a written reason (`test_the_database_limit_goes_up_first_and_down_only_for_a_reason_that_holds`, `test_scaling_down_is_refused_without_a_reason_and_written_with_one`); the rule is in HOSTED-LOADS "Adjusting a running load" (2026-11-30 14:44 ET).
- [x] A step restarted with other workers in a forced load gets its own bundle folder: ticket 18, merged as #2285 and merged into this branch; `tests/unit/test_rules_loading.py` passes here. (2026-11-30 15:16 ET)
- [x] Review findings fixed: a raise stays inside what the store can take, a restart waits for one worker, a stated count stops at the store's, a drain is named on every step it holds, unreadable limits are said, the scaler builds on the latest limits and waits for a lowering to take effect, `--clear` recovers a bad value, HOSTED-LOADS states the recovery rules. Twelve new tests failed before (`test_load_jobs.py`, `test_load_limits.py`). (2026-11-30 15:12 ET)
- [x] Second review: a raise is asked only for a count the restart is given (one rule for the controller, the start and the restart), a restart never waits, a drain is named across lanes. Nine tests failed before (`test_a_raise_is_asked_only_for_a_count_its_restart_would_get`, `test_a_moved_steps_restart_never_waits` and neighbours). (2026-11-30 15:21 ET)
- [ ] Code review (Standards, Spec, GoF) and merge.
- [ ] Built and deployed.
- [ ] Seen on a load: a changed limit applied, a waiting step admitted, a step moved at a bundle boundary.
- [ ] ~~`load_jobs.py --auto` removed.~~ deferred: it stays as a scheduler that starts steps and changes no worker count.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "Adjusting a running load" (2026-11-30 14:40 ET).
