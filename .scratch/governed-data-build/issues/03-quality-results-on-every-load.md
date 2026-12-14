# Quality results are visible after every load

Type: task
Status: open
Blocked by: none

## What to build

The load runs its checks and the Bookkeeping receipts carry each result. A publish after the load (`rules catalog publish --bookkeeping-run`, run by `load_jobs.py` and `infra/load-pipeline/aws-catalog.sh`) posts them to OpenMetadata. Today every rule there shows no result, and the publish prints "not published" when the catalog is not configured.

## Done when

- The read-back of every load runs the publish, and the proof fails when a registered rule has no result for that load.
- The reason all 68 rules show no result today is found and recorded.
- A failing rule on a dataset is shown in OpenMetadata with its failure action and row count.

## Parts

- [ ] Find why the 68 rules in the local OpenMetadata have no result (the receipts, the catalog configuration, or the publish not run)
- [ ] Run the publish for one real load on a disposable store and read the results back
- [ ] Make the read-back of a load fail when a registered rule has no result
- [ ] Prove the failing case with one rule that fails on planted rows
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
