# 04. Every lane takes the next ready step

Status: in progress

Operator, 2026-12-04: "you should be re assiginging the lanes based on the capacity", "never set the lane by hand it is like a
lane in the highway", "the dependency is the only fixed constraint", "all lanes must be running someting all the time".

Measured on the running load at 2026-12-04 15:35 ET: one lane had work (11 steps queued one behind another), every other lane had ended.

## Parts

- [x] The load jobs file sets no lane; the order lane position carried is declared as `waits_for` (test_no_step_names_a_lane…, test_a_later_batch…) (2026-12-04 15:35 ET)
- [x] A lane is a slot that takes the next ready step; the lane count is the workers the load carries, 8 on the hosted store (test_every_step_whose_waits_are_done_is_ready…, failed on main: `['a1'] == ['a1', 'a2']`) (2026-12-04 15:35 ET)
- [x] While more steps are ready than lanes can feed, each starts with its share of the workers (test_lanes_take_different_ready_steps…) (2026-12-04 15:35 ET)
- [x] Status, limits, monitor board and `load.sh` follow the numbered lanes (tests/unit/test_load_monitoring.py, test_load_limits.py) (2026-12-04 15:35 ET)
- [x] Skills and runbook state the design (guide and skill lint tests) (2026-12-04 15:35 ET)
- [x] Replay of the real load jobs through the lane code, each step taking its time bound, no store or memory limit (an estimate): fixed lanes end at 6,360 minutes, ready-work lanes at 1,830, lanes in use 99% (2026-12-04 15:35 ET)
- [x] load-monitoring SKILL.md: the lane board is grouped by source (rebased on PR #2415; skill lint tests) (2026-12-04 15:51 ET)
- [x] Code review (Standards, Spec, GoF; `risky-reviewer`). Fixed: priority 1 steps keep their own workers; the share counts only this load's steps; a dead lane's step is recorded whatever the lane count and after a task timeout; a paused lane gives its step back; seven lane-carried orders declared as waits; restart note, comments, runbooks and fixtures (843 tests) (2026-12-04 15:51 ET)
- [x] The replay takes each step's bound whatever its workers, so it leaves out that a step started with a smaller share runs longer (2026-12-04 15:51 ET)
- [ ] PR merged on green (no deploy while a load runs)
- [ ] Watch the first load on the new lanes: workers, store waits and memory
- [ ] Learning → skill: data-operations HOSTED-LOADS "A lane is a slot", init runbook "Fit the whole load into the window"
