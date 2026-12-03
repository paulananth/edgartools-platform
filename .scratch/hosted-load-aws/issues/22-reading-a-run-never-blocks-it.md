# Reading a run's quality never blocks it

Status: resolved
Type: task

On 2026-11-30 `aws-catalog.sh` on the Mac, after a successful AWS load, left the last run of each of the 31 steps
`blocked` ("Corrupt control document") with no completion time. `quality.aggregate` read each run through
`Bookkeeping._frozen`, which blocks a run whose documents cannot be read; an AWS run's documents are `file://` paths on
its task's disk. The loaded data and the mirror were not touched. Operator: "Yes" to the fix (recorded 2026-11-30 18:48 ET).

## Checklist
- [x] A failing test, then the change: `test_reading_a_runs_quality_leaves_a_complete_run_as_it_is` (missing, corrupt) saw the complete run changed; 69 Bookkeeping tests passed after, on PostgreSQL (2026-11-30 18:42 ET)
- [x] Learning → skill: bookkeeping "Status mode" and data-operations HOSTED-LOADS, the catalog bullet (2026-11-30 18:42 ET)
- [x] Review (Standards, Spec, GoF): GoF leave it; Spec found `bookkeeping checks` still blocking, fixed with its test failing first (2026-11-30 18:48 ET)
- [ ] ~~Repair the 31 blocked runs in the hosted Bookkeeping~~ moved to ticket 24: they were closed as abandoned.
- [ ] ~~Publish an AWS run's quality results~~ deferred: its documents are on the task's disk; keeping them is a separate decision.
