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
- [x] `clean.sh` removes the loader images no container uses (2026-12-20 20:16 ET)
- [ ] The held evidence of the last local loads published, then their bundles removed
- [ ] The captures on this disk removed once the bucket holds each file, by size and receipt
- [ ] An AWS load's documents in the bucket (`load/manifests`, 14.3 GB in 21,049 objects) are removed once its catalog status is published
- [x] Learning → skill: data-operations HOSTED-LOADS, a load cleans up when it succeeds (2026-12-20 20:16 ET)
