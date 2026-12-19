# 11. A worker whose driver is gone is counted for its part

Status: open

From ticket 10's review: a part's workers name no capture run, so they join their part as its driver's descendants. A
worker whose driver is gone (reparented to pid 1) then belongs to no part, and its memory is left out of `held_gb`,
`unreached_peaks` and `sampled_peak` until the part restarts: a restarted part can read more room than it has. Only the
worker's `--work-run-id` could tie it to a part, and the scheduler keeps no work run for a part.

- [ ] Decide how a part knows its work runs (Bookkeeping's runs of its capture runs, or the driver's log), then count a worker of those runs for the part
- [ ] Proof on a disposable store: kill a part's driver while its workers run; the part's held memory still counts them
- [ ] Learning → skill: data-operations SKILL.md, "Load terminology"
