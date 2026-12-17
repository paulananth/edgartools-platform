# One-time load: a fresh store, a new source, the first full load

Part of the `data-operations` skill. Read this for a load that happens once per store or per source; the mechanics every load shares (the gate,
where a load runs, how it behaves, stopping) are in [HOSTED-LOADS.md](HOSTED-LOADS.md). After the first load passes, [the daily load](HOSTED-LOAD-DAILY.md)
takes over.

## Init: a fresh or reset store

A new Snowflake account is a fresh store: its instance, logins, AWS secrets and mirror come first (aws-snowflake-operations, "A new,
empty Snowflake account"), then this init and one first full load follow. Silver, source and bronze files stay where they are. A load is not started
until the worker file and the deployed logins secret name the new instance (the same section; the gate's `ACCOUNT` check).

1. Verify Data Platform initialized the store. Use [Hosted reset](HOSTED-RESET.md) only for an explicitly approved reset; adding a source does not require one.
2. Prepare the worktree: `uv sync --extra s3 --extra mdm-runtime --extra mirror` (`uv run` alone may create `.venv` without SQLAlchemy and the
   other MDM dependencies, so a preflight fails before it reaches the store). Run project Python with `uv run`; source the private hosted
   environment file in the same shell without printing its values. This prepares local tooling: the load runs from the loader image.
3. Verify roles, registered merge policy and Dataset Contracts, worker grants and Silver tables against the initialization runbook. Send missing prerequisites to their owners; Data Operations does not apply DDL.
4. Use a fresh run label. On AWS it is the execution's name (`aws-<date ET>`, never one used before). On the Mac do not set `RUN`: the load script makes
   one (`infra/load-pipeline/run-label.sh`: `local-<date ET>`, `-2`, `-3` when its state file is in the logs folder) and prints it; set `RUN=<printed label>`
   only to resume that load. Confirm the state is fresh (zero done subpipelines) and take the subpipeline count from the current loader's job list.

## New source readiness
1. Data Onboarding owns source configuration, target declarations, approved Silver specs and first-time source-table creation. Bookkeeping owns the load-job subpipelines; Data Platform owns store schemas and managed-mirror procedures. Data Operations starts after those prerequisites are ready.
2. Check wiring through [INSTALL-SOURCE.md](INSTALL-SOURCE.md), then run the prerequisite check of the configured subpipeline with `load_jobs.py --prerequisites --only <subpipeline>`. `--begin` and a prerequisite check refuse a subpipeline with a missing dependency, subpipelines that wait on each other, or a named subpipeline that is neither done nor earlier in the run.
3. A run label names state and logs, never an input. A changed `capture_label` or fact changes the input of every record it reaches; the Change Journal processes those files again and the Stage refuses them under the same revision, so increase `--revision` above the last load's.

After readiness passes, verify the deployed loader image contains the approved source configuration. Route image-only updates through [AWS and Snowflake Operations](../aws-snowflake-operations/SKILL.md#image-management); use `infra/load-pipeline/aws-image.sh <commit>` rather than Terraform. Start the configured source subpipelines and required dependencies only ([Where a load runs](HOSTED-LOADS.md#where-a-load-runs)). Reconcile loaded counts against the retained delivery, publish status with `infra/load-pipeline/aws-catalog.sh <run>`, and read the pipeline status back.

## The first full load
1. The gate prints `READY` (HOSTED-LOADS, "The gate"). The Change Journal is empty, so every file of every delivery is selected: the time is the whole of
   the lanes, never the changed part. Plan it against the operator's 2-hour window (`LOAD_DEADLINE_HOURS`; a miss is reported once, never a stop).
2. Start it with no subpipeline names, so every lane starts at once and the finish follows: an AWS execution (or on this Mac `infra/load-pipeline/load.sh`); HOSTED-LOADS, "Where a load runs", has the flags and what follows a success (the mirror's refresh, the catalog's publish).
3. Done when the state file has `chain done`, every subpipeline of the load jobs file is done, and the report names each subpipeline's loaded counts. A subpipeline
   that fails stops only what depends on it: fix, merge, and start again (HOSTED-LOADS, "How a load behaves": the same `RUN` on the Mac, a new
   execution on AWS).
4. A forced replay (`--force`, every document again) is not a first load: only when the operator names it, with its own fresh label.
5. Hand over: from the next delivery on, run the daily load. Do not reset the store to "start clean" for a daily run.
6. Gold's dbt build (init step 8c) runs once after this first load, not after each daily load: Gold is views over the mirror, which carries every load's writes.
