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
- [ ] ~~The captures on this disk removed once the bucket holds each file, by size and receipt~~ deferred to data-gaps 13 and 29: their forced reloads read these files from this machine
- [ ] An AWS load's documents in the bucket (`load/manifests`, 14.3 GB in 21,049 objects) are removed once its catalog status is published
- [x] A cleanup never removes what a run still needs (Tessl findings on #2896). A load removed every stopped bundle of its source and target, so of eight subpipelines that load one source at once, the first to finish took the others' bundles, and a run left as it is lost its files. `load_jobs.py --clean-stopped` judges them once no load runs, by Bookkeeping's unfinished runs, and removes nothing when Bookkeeping does not answer. `test_a_load_that_succeeds_removes_no_bundle_but_its_own` failed first (the other load's `documents.json` was gone). On the local folder it removed the 1 stopped bundle, whose run Bookkeeping does not hold as unfinished, in 4 s (2026-12-20 20:49 ET)
- [x] `clean.sh` reads folder names up to a NUL, so a name with a line break never becomes another path (Tessl finding on #2896): `test_a_folder_name_holding_line_breaks_never_sends_the_clean_outside_the_manifest_folder` failed first (the clean stopped on a path that is not there) (2026-12-20 20:49 ET)
- [x] Two runs whose input manifests share a folder each keep their check counts, `manifest/quality-<run>.json` (Tessl finding on #2896): the test failed first (`Artifact hash mismatch`) (2026-12-20 20:49 ET)
- [x] The disk is freed before the catalog is told, which may take minutes for each subpipeline, and the cleanup tests answer Docker with a stub (Tessl findings on #2896): the order test failed first (no cleanup step was called) (2026-12-20 20:49 ET)
- [x] The finding that a failed publish loses its evidence does not hold: every target runs at grain `run`, whose check counts are kept in the bundle and read by a later `--catalog-status` (2026-12-20 20:49 ET)
- [x] Learning → skill: data-operations HOSTED-LOADS, a load cleans up when it succeeds (2026-12-20 20:16 ET)
- [x] Learning → skill: data-operations HOSTED-LOADS, stopped bundles are judged by Bookkeeping once no load runs (2026-12-20 20:49 ET)
- [x] A bundle whose load died once its run was complete keeps its check counts, and no stopped bundle is judged while a load runs (review findings on #2900): `--clean-stopped` releases a bundle and `clean.sh` empties it. `test_stopped_bundles_are_not_judged_while_a_load_runs` failed first (`assert 0 == 1`) (2026-12-20 20:53 ET)
- [x] Learning → skill: data-operations HOSTED-LOADS, `--clean-stopped` refuses while a load runs (2026-12-20 20:53 ET)
- [x] A finished load leaves no preparation readings (the operator: "cleanup disk after load add it to skill if debree found"). After a full load the manifest folder held 1.4 GB, almost all of it the parts of a preparation's readings; a later load reads only the cached answer beside them. `clean.sh` removes each `*.reading.json` and its parts; `test_clean_removes_preparation_readings_and_keeps_the_cached_answer` failed first (the report named no preparation readings and the files stayed) (2026-12-23 06:45 ET)
- [x] Learning → skill: data-operations HOSTED-LOADS, look for debris after a load and put what nothing reads into `clean.sh` (2026-12-23 06:45 ET)
