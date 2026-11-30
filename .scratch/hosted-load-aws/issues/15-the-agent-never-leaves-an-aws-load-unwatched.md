# The agent never leaves an AWS load unwatched

Status: claimed
Type: task

Operator, 2026-11-30: "Do we need to use agent hooks for monitoring if so can we install temp hooks"; "I want agent to
control everything"; "Add the hooks to the monitoring skills".

A watcher of the load `aws-20261130` ended at its deadline (08:45 ET), no other was started, and the load's end (10:00 ET)
was first read at 11:33 ET. A watcher's exit wakes the agent, but nothing held the agent to starting the next one.

Pre-code consult (`gof-refactor-reviewer`'s judgement): no pattern; one script, the AWS read passed in so tests give it.

## Checklist
- [x] A temporary Stop hook and watcher on this machine, six verdicts tried against stand-in AWS replies (2026-11-30 11:52 ET).
- [x] `load-monitoring` holds them: `scripts/aws_watch.py` (`watch`, `install`, `remove`, `hook`), state outside any checkout: `tests/unit/test_aws_watch.py` (2026-11-30 11:52 ET).
- [x] The hook runs under the system's Python 3.9, and `install` refuses a linked worktree (`test_the_hook_runs_under_the_systems_python`; both tried on this Mac) (2026-11-30 11:52 ET).
- [x] Proved on real AWS data, read only: the watcher gave `aws-20261130`'s 31 finished steps and its end, a second one nothing new; the hook found no running load (2026-11-30 11:52 ET).
- [x] The skill states the rule and `data-operations` points to it (2026-11-30 11:52 ET).
- [x] Review fixed: a missing script no longer holds every turn; a watcher is a held lock, not a process id; a second watcher is refused; failed reads end the watcher and are never read as quiet; the turn's second end gives a notice; `remove` keeps a hook sharing the entry (`tests/unit/test_aws_watch.py`) (2026-11-30 12:00 ET).
- [x] Code review (Standards, Spec, GoF) and merge: #2278 on main (2026-11-30 12:08 ET).
- [x] Installed from the main checkout; the temporary hook taken out of the settings, then its folder removed; the installed command, run with no load, let the turn end (2026-11-30 12:08 ET).
- [ ] Seen on a load: the hook holds a turn that ends with no watcher.
- [x] Learning → skill: `skills/load-monitoring/SKILL.md`, "Watching an AWS load from the agent" (2026-11-30 11:52 ET).
