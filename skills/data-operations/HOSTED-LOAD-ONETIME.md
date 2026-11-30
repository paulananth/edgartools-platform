# One-time load: a fresh store, a new source, the first full load

Part of the `data-operations` skill. Read this for a load that happens once per store or per source; the mechanics every load shares (the gate,
where a load runs, how it behaves, stopping) are in [HOSTED-LOADS.md](HOSTED-LOADS.md). After the first load passes, [the daily load](HOSTED-LOAD-DAILY.md)
takes over.

## Init: a fresh or reset store
1. Clear the stores for a fresh load, with the mirror kept: [Hosted reset](HOSTED-RESET.md).
2. Prepare the worktree: `uv sync --extra s3 --extra mdm-runtime --extra mirror` (`uv run` alone may create `.venv` without SQLAlchemy and the
   other MDM dependencies, so a preflight fails before it reaches the store). Run project Python with `uv run`; source the private hosted
   environment file in the same shell without printing its values. This prepares local tooling: the load runs from the loader image.
3. Walk every step of the init runbook (`docs/runbooks/edgar-intelligence/init.md`): the roles (`infra/scripts/harden-hosted-roles.py --confirm`,
   owner login), the merge policy and every Dataset Contract registered, every worker profile granted, the silver tables created. The report
   says which steps ran and which did not; never write a step off without reading why.
4. Use a fresh run label. On AWS it is the execution's name (`aws-<date ET>`, never one used before). On the Mac do not set `RUN`: the load script makes
   one (`infra/load-pipeline/run-label.sh`: `local-<date ET>`, `-2`, `-3` when its state file is in the logs folder) and prints it; set `RUN=<printed label>`
   only to resume that load. Confirm the state is fresh (zero done steps) and take the step count from the current loader's job list.

## Add: a source or a step
1. Wire and check the source: [INSTALL-SOURCE.md](INSTALL-SOURCE.md) (`rules sequence check`, `rules check`, `rules register`; silver tables
   first, `infra/scripts/deploy-silver.sh <name>`: a load creates no table and stops when one it writes is missing).
2. Add its steps to the load jobs file, which alone decides what runs: the state machine names no lane and no step. A step names its lane,
   its `workers`, the steps it needs (in any lane) and `one_document: true` when its delivery is one document (it waits for all its workers
   and is never moved). Start each step at its declared workers; declare a measured `peak_gb` from the `sampled peak` on its `done` line.
3. Plan it (HOSTED-LOADS, "Plan a load without loading it"): `load_jobs.py --plan --only <step>` (or `--lane`) prints the documents, the bundles and the open runs a load would finish first.
   A plan of every step takes minutes. `--begin` and a plan refuse a step that waits on a step that does not exist, on lanes that cannot finish, or,
   for named steps, on a step neither done nor earlier in the run.
4. A run label names state and logs, never an input: a new `RUN` loads the same records. A changed `capture_label` or fact is a new input of every
   record it reaches: the Change Journal processes those files again and the Stage refuses them under the same revision, so it needs `--revision`
   above the last load's.

## The first full load
1. The gate prints `READY` (HOSTED-LOADS, "The gate"). The Change Journal is empty, so every file of every delivery is selected: the time is the whole of
   the lanes, never the changed part. Plan it against the operator's 2-hour window (`LOAD_DEADLINE_HOURS`; a miss is reported once, never a stop).
2. Start it with no step names, so every lane starts at once and the finish follows: an AWS execution (or on this Mac `infra/load-pipeline/load.sh`); HOSTED-LOADS, "Where a load runs", has the flags and what follows a success (the mirror's refresh, the catalog's publish).
3. Done when the state file has `chain done`, every step of the load jobs file is done, and the report names each step's loaded counts. A step
   that fails stops only what depends on it: fix, merge, and start again (HOSTED-LOADS, "How a load behaves": the same `RUN` on the Mac, a new
   execution on AWS).
4. A forced replay (`--force`, every document again) is not a first load: only when the operator names it, with its own fresh label.
5. Hand over: from the next delivery on, run the daily load. Do not reset the store to "start clean" for a daily run.
6. Gold's dbt build (init step 8c) runs once after this first load, not after each daily load: Gold is views over the mirror, which carries every load's writes.
