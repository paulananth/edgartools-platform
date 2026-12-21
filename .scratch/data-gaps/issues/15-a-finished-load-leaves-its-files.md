# A finished load leaves its files on the disk

Type: task
Status: open
Kind: loader issue
Blocked by: none

The operator: "clear out local disk also fix the skills and scripts once load finishes must cleanup" (2026-12-20). The loader's files held 20 GB in 387 bundle folders after the last local load.

1. **Why is the disk full?** Bundle folders of finished loads stay. 2. **Why?** Nothing ran `clean.sh`. 3. **Why?** A skill asked a person to run it after publishing the catalog status. 4. **Why by hand?** The bundles hold the evidence the status is published from, so an automatic clean without the publish lost it. 5. **Root cause:** the two steps that must follow a load in order belonged to no script.

## Checklist

- [x] `load.sh` publishes the catalog status and then runs `clean.sh` when its load succeeds; a failed load and a prerequisite check keep every file. `tests/contracts/test_a_finished_load_cleans_up.py` failed first (no status was published: `not enough values to unpack`, on a catalog that answers and one that does not); 6 pass with `clean.sh`'s own (2026-12-20 20:16 ET)
- [x] A stopped run's bundle survives a later load that succeeds (review finding): `clean.sh` keeps a bundle that holds `documents.json`; `test_clean_keeps_the_bundle_of_a_run_that_stopped` failed first (the stopped bundle was gone); on the local folder 375 of 387 are verified and 12 stay (2026-12-20 20:16 ET)
- [x] An unverified bundle is checked, then restarted or removed (the operator: "always cleanup so unverified must be checked first and either restarted or cleaned"): a load restarts its source's open runs and, once it succeeds, removes what stopped loads left; `clean.sh` removes a bundle that never had a run. `test_a_load_that_succeeds_removes_what_earlier_stopped_loads_left` and `test_clean_keeps_the_bundle_of_a_run_that_stopped` failed first (the dead folders were still there). The 12 local ones: Bookkeeping holds no open or blocked run (2026-12-20 20:25 ET)
- [x] `clean.sh` removes the loader images no container uses (2026-12-20 20:16 ET)
- [x] A run keeps its check counts (`manifest/quality.json`) and the catalog step reads them. Found while publishing the last local loads: of 157 subpipelines 0 quality results were published, since the step reads each unit's receipt from Bookkeeping and a run-grain load records none there. `test_a_run_keeps_its_check_counts_beside_its_input_manifest_for_a_catalog_that_was_down` failed first (2026-12-20 20:25 ET)
- [ ] ~~The held evidence of the last local loads published~~ not done: those runs kept no summary, and the next load of each source gives its rules a new result
- [x] The bundles of the last local loads removed: `clean.sh` run on the local folder took it from 20 GB to 1.0 GB, 386 bundles; 1 stopped bundle waits for the next load of its source (2026-12-20 20:25 ET)
- [ ] The captures on this disk removed once the bucket holds each file, by size and receipt
- [ ] An AWS load's documents in the bucket (`load/manifests`, 14.3 GB in 21,049 objects) are removed once its catalog status is published
- [x] Learning → skill: data-operations HOSTED-LOADS, a load cleans up when it succeeds (2026-12-20 20:16 ET)
