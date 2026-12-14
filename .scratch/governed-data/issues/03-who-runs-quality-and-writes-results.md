# Who runs a dataset's quality rules and writes the results to OpenMetadata

Type: grilling
Status: resolved
Blocked by: 01

## Question

A Governed Dataset needs quality rules that run on every load with visible results. Today OpenMetadata holds the platform's checks as cases on a custom test platform it does not execute, and results arrive only from a file or verified Bookkeeping receipts. Which component executes the MDM and silver checks in the decoupled design (Bookkeeping, the platform engine, or an external executor), and how do its results reach OpenMetadata on every load?

## Parts

- [x] Find where the checks run today (2026-12-14 06:54 ET): silver checks run in the lane's land step (`workers/silver_land.py`), MDM checks when records are read for the merge (`mdm/adapters.py`); neither runs in the finish, which runs only the links and the lookups.
- [x] Find how results reach the catalog today (2026-12-14 06:54 ET): `load_jobs.py` publishes each done subpipeline's results with `rules catalog publish --bookkeeping-run` (the verified Bookkeeping receipts, one result per case and load) when the catalog's address and token are configured; `infra/load-pipeline/aws-catalog.sh <run>` does it for a hosted run.
- [x] The decision taken with the operator (2026-12-14 06:54 ET): keep the checks in the load's own steps and keep the publish after the load; one question, answered "yes, agreed".
- [x] The answer recorded under `## Answer` (2026-12-14 06:54 ET)
- [ ] ~~Find why all 68 rules in the local OpenMetadata show no result~~ deferred to ticket 06: it needs a hosted run's receipts and the catalog configuration, neither read here.
- [x] Learning → skill: none now. HOSTED-LOADS step 6 already names the post-load publish; the data-quality skill changes when results are checked per source.

## Answer

**The load runs the checks; Bookkeeping receipts carry the results; a publish step after the load posts them to OpenMetadata. No external executor.**

1. **Execution stays in the load.** Silver checks run in the lane's land step and MDM checks in the merge path, one work unit at a time. They run on every load because the step runs them; nothing is added.
2. **The record is the Bookkeeping receipt.** A step that lands rows or merges records names its quality evidence check (`silver.quality.evidence.v2`, `mdm.quality.evidence.v1`). The receipt reader in `bezalel/bookkeeping/clean/quality.py` admits both kinds.
3. **OpenMetadata gets results by a publish after the load, never during it.** The finish (links and lookups) is not involved, a load never reads or writes the catalog, and a failed publish never fails a load. The publish already exists: `rules catalog publish --bookkeeping-run`, run for each done subpipeline when the catalog is configured, and `infra/load-pipeline/aws-catalog.sh` for a hosted run.
4. **OpenMetadata does not execute the checks.** Its test cases stay on the custom platform it does not run; it only shows definitions and posted results. An external executor would run the same rules twice.
5. **The gap to close in the build, not in this design.** The publish is a step someone or a script must run; with no catalog address and token configured it says "not published". Every rule in the local catalog shows no result today. Whether that is because the step was not run or was not configured is not known. The Governed Dataset's "results visible" part needs the publish to be part of every load's read-back, with a read-back that fails the proof when a rule has no result.
6. **Seven wastes, checked.** No new runner, no second executor, no second place for results (overproduction and overprocessing).

Open for later tickets: the quality-in-AutoOntology ticket (04), which asks what AutoOntology does with quality, now that results live in receipts and OpenMetadata.
