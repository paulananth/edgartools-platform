# A step restarted in a forced load keeps its own bundle folders

Status: open
Type: bug

On the forced load `aws-20261130-force`, `openfigi-answers` was moved from 4 to 2 workers at 14:20 ET and gave up at
14:41 after three attempts, with the steps that wait for it.

Cause, from the load's log: a forced load keeps one `--as-of` for every process of a step, and the bundle folders were
named by that time and the bundle's number (`edgar_warehouse/rules/loading.py`). The restarted step finished the three
runs open at the move (bundles 5 to 7), which leaves their folders, then loaded bundles 5 to 7 again into the same
folders. A run's files are never overwritten, so each new run was refused its `processed.json` (`Artifact hash
mismatch`) on every attempt.

The stopped load also left 9 runs `running` in the hosted Bookkeeping, counted 2026-11-30: `openfigi` mastering 3,
`sec.ipo` silver 3, `sec.submissions.person` mastering 2, `sec.nport.security` mastering 1. Their frozen files were on
the stopped task's disk, so a later load could neither finish them nor get past them.

A run whose files are not on this machine is left as it is, not abandoned: the files may be on another machine that
shares the Bookkeeping and is still loading.

The other error of that load (`company`, a catalog reading missing) has another cause: ticket 19.

## Checklist
- [x] A failing test: `test_a_forced_load_started_again_finishes_the_open_run_and_loads_its_bundle_again`; on the old code its second load raised `RunStopped` ("Artifact hash mismatch") before its assertions. (2026-11-30 15:03 ET)
- [x] Each bundle is prepared in a folder of its own: that test and `test_a_bundle_is_never_prepared_in_the_folder_of_a_run_left_as_it_is` pass. (2026-11-30 15:03 ET)
- [x] A run whose frozen files are not on this machine is left and named, and the load goes on: `test_a_run_whose_prepared_files_are_not_on_this_machine_is_left_and_the_load_goes_on` failed on the old code on `left_as_they_are` being empty. (2026-11-30 15:03 ET)
- [x] The comment on a forced load's attempts says each prepares every document again, as the stopped load's log shows. (2026-11-30 15:03 ET)
- [x] A run finished by a later process removes its bundle folder (spec review): the first test failed on `assert not list(...rglob("bundle-*"))` before. (2026-11-30 15:06 ET)
- [ ] Reviewed and merged.
- [ ] Built and deployed.
- [ ] Seen on a load: the 9 runs named as left, and their steps load.
- [ ] ~~A forced step's restart carries on from what its earlier attempt loaded~~ deferred to ticket 20: it changes what the Change Journal skips in a forced load.
- [x] Learning → skill: data-operations `HOSTED-LOADS.md`, "Run files". (2026-11-30 15:03 ET)
