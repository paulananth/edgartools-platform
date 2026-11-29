# Hosted loads: init, load, add

Read before initializing, adding to, starting or resuming a load on the hosted instance. Each rule is a cause met on a real load.
The order: **init** (a fresh or reset store), **add** (a source or step), **the gate**, **load**, **stop**.

## Init: a fresh or reset store
1. Clear the stores for a fresh load, with the mirror kept: [Hosted reset](HOSTED-RESET.md).
2. Prepare the worktree: `uv sync --extra s3 --extra mdm-runtime --extra mirror` (`uv run` alone may create `.venv` without SQLAlchemy and the
   other MDM dependencies, so a preflight fails before it reaches the store). Run project Python with `uv run`; source the private hosted
   environment file in the same shell without printing its values. This prepares local tooling: the load runs from the loader image.
3. Walk every step of the init runbook (`docs/runbooks/edgar-intelligence/init.md`): the roles (`infra/scripts/harden-hosted-roles.py --confirm`,
   owner login), the merge policy and every Dataset Contract registered, every worker profile granted, the silver tables created. The report
   says which steps ran and which did not; never write a step off without reading why.
4. Do not set `RUN`: the load scripts make a fresh label (`infra/load-pipeline/run-label.sh`: `aws-<date ET>` or `local-<date ET>`, `-2`, `-3` when
   taken; taken means a state file in the logs folder or, on AWS, a run folder in the bronze bucket) and print it. Confirm the state is fresh (zero
   done steps) and take the step count from the current loader's job list. Set `RUN=<printed label>` only to resume this same load.

## Add: a source or a step
1. Wire and check the source: [INSTALL-SOURCE.md](INSTALL-SOURCE.md) (`rules sequence check`, `rules check`, `rules register`; silver tables
   first, `infra/scripts/deploy-silver.sh <name>`: a load creates no table and stops when one it writes is missing).
2. Add its steps to the load jobs file, which alone decides what runs: the state machine names no lane and no step. A step names its lane,
   its `workers`, the steps it needs (in any lane) and `one_document: true` when its delivery is one document (it waits for all its workers
   and is never moved). Start each step at its declared workers; declare a measured `peak_gb` from the `sampled peak` on its `done` line.
3. Plan it: `load_jobs.py --plan --only <step>` (or `--lane`) prints the documents, the bundles and the open runs a load would finish first.
   A plan of every step takes minutes. `--begin` and a plan refuse a step that waits on a step that does not exist, on lanes that cannot finish, or,
   for named steps, on a step neither done nor earlier in the run.
4. A run label names state and logs, never an input: a new `RUN` loads the same records. A changed `capture_label` or fact is a new input of every
   record it reaches: the Change Journal processes those files again and the Stage refuses them under the same revision, so it needs `--revision`
   above the last load's.

## The gate: nothing loads until the infrastructure is ready and tested
`scripts/readiness.py` checks hosted readiness and writes `readiness.json` in the stores folder only on a full pass; `load_jobs.py` refuses to
start, resume or finish a load without it (the read-only `--plan`, `--list`, `--status` and `--catalog-status` still run). A pass belongs to one
store generation (a reset closes the gate), one commit and one day. The gate that counts is the one the loader image runs as a load's first state:
a pass on the Mac proves only the Mac, so a check reads through a Python driver the image installs, never a command-line tool.

The gate holds only operations controls: a fact about the live stores, logins, captures or mirror that the build cannot fix and that a load
cannot cheaply discover for itself. Build-time controls are not re-checked here: that the code is `main`'s and passed CI (the image is built only from
such a commit, and `aws-load.sh` runs only the image of `main`'s newest), that the skills' commands resolve, the engine loads and the image holds the rules
and sources (the engine tests and the image's smoke run), and the task's disk and CPU (Terraform). The access audit is not a load control: it runs on
its own and on every access change (access-audit skill).

The checks: the loader holds its connection limit, memory ceiling and timeouts; RDM holds its codes and silver a table per spec; every step has a
capture; no load runs and the loader has no session; every duty file's login connects to its databases; the run's state file is this store's; the merge
policy, every Dataset Contract and every worker profile are registered and granted; the managed mirror holds exactly its listed tables. A fact that
cannot be read is a failure: fix what it names and run it again; there is no switch to skip it.
`MIRRORED unreadable (Snowflake error 090073)` is a resource monitor over its quota (`snowflake_resource_monitor` of the Snowflake access root;
`SHOW RESOURCE MONITORS`, its `level` column): an account administrator raises `monthly_credit_quota`, or the load waits for the monthly reset.

## Before a load starts
- **The engine must match the code.** A Rust change reaches a load only after `readiness.py --build-engine`. A step that fails with a missing
  method or an unknown normalizer on today's `main` is a stale engine, not a data fault: rebuild, then run the gate again.
- **A load that ends at once after a reset has read a stale state file.** The state file's `chain store` line names the store and the database's
  generation; a file with an old marker, or none, is set aside (kept, renamed). A load that ran no step and printed `chain done` is the sign.
- **`EDGAR_WAREHOUSE` names the executable** (`.venv/bin/edgar-warehouse`), never its folder ("Permission denied" on every step).
- **Mount every folder a run's documents live in.** A run driven again reads its frozen rules and input manifests from the manifest root
  (`BOOKKEEPING_MANIFEST_ROOT` in `worker.env`); unmounted, the engine says "Corrupt control document": check the mounts first. The logins and
  captures are mounted read-only; the stores folder, `LOGS` and the manifest root are written. A forced or killed load leaves unfinished
  runs, which the next default load drives first, with the same mounts.
- **Nothing else runs beside a load.** One load at a time (Step Functions' own record; no lock file). Never start `load_jobs.py` on the Mac
  beside the worker. A plan or smoke run before a load repeats readiness and is skipped.

## Where a load runs
A load runs in the loader image, never in a checkout: `.github/workflows/loader-image.yml` builds it only from a `main` commit that passed CI
(`loader-sha-<commit>` on ghcr.io); both scripts refuse while the image of `main`'s newest commit is not built.
- **On AWS (a whole load, and any large write):** `infra/load-pipeline/aws-load.sh [--finish] [<step>...]` copies the image to ECR, the
  captures to `s3://<bronze>/load/`, the logins to Secrets Manager; applies `infra/terraform/load-machine` (one Step Functions state machine and
  one 16 vCPU, 120 GB ARM Fargate task); runs one execution; stops the task when it ends. `--plan <step>` runs readiness and plans, read only;
  `--prepare` stops before the task; `--catalog` publishes a finished run to the catalog. The task holds no provider identity (captured files
  only). Its state, logs and run documents are in `s3://<bronze>/load/runs/<RUN>/` (copied every minute and at a stop); a task started again
  with the same `RUN` takes them back and carries on. It costs about 1 USD an hour and stops itself after `max_hours` (24).
- **On this Mac:** `infra/load-pipeline/load.sh [--plan] [--finish] [<step>...]` pulls the image, starts Step Functions Local and one
  worker, runs readiness, then every lane and the finish. Stop OpenMetadata first (`infra/scripts/catalog-services.sh stop-catalog`): its stack
  (about 1.3 GB of heap) and the lanes share the container runtime's memory.
- **Both:** no step names means every lane at once, then the finish. A load runs no plan: its first state is readiness. `--force` (never with
  `--plan`) is force publish for every job of the run, with one time and one revision per job; it gets its own fresh label; run it only when the operator names
  it, and say the estimate against the 2-hour window first. Restart a forced load with `--force --in-lanes <the steps left>`: without `--in-lanes`
  a forced load repeats every job in full. `LOAD_DEADLINE_HOURS` (default 2) is the operator's window: a miss is reported once, never a stop.
- **After the execution succeeds:** the mirror is refreshed so Gold reads the load at once (`mirror_refresh.py`), then each done step's quality
  results and status are published to the catalog (`load_jobs.py --catalog-status`; `aws-load.sh` copies the run's logs back first, since the task
  cannot reach this Mac's catalog). OpenMetadata stays up for a load on AWS. The catalog takes no part in the load itself.
- **Grafana** on the Mac shows the load (`load-monitoring`, "Where the exporter runs"); `aws-load.sh` points its Prometheus at the task's exporter.

## How a load behaves
- **Every lane starts at once; the longest chain of steps sets the time.** Each lane runs its steps in order, each holding until the steps it
  needs are done. The lane count is the workers the compute carries over the widest first step's workers: more lanes are killed by memory.
- **Admission and the controller follow free memory and the store, never a fixed number** (`admit` and `control` in `load_jobs.py`). A step
  starts when the container's free memory covers half its declared workers and the store carries its floor, then with as many as fit; with no
  other load running it starts at that half. A thread moves at most one running step's workers every 30 seconds, only just after a bundle
  completes, and never a step of one bundle, one declared `one_document`, or one shed earlier in its attempt. The state file says
  `controller moves <step> from N to M workers`. A step that shows `attempt 1 start` again and again with `scheduler moves` lines between is
  losing its work: stop the scheduler (not the steps), let the step finish, then run what follows with `--only` and `--finish`.
- **The store bounds the load, not only its compute.** The load jobs file's `stores:` entry (`LOAD_STORE`, `hosted`) carries four workers to a
  core and half its memory in `work_mem` shares; a step waits (`waits for the store`) rather than overload it. `53200: memory` is the store
  full: read the instance's log and metrics (`database-monitoring`). The one worker limit (`worker_budget`, its `limit` naming store, memory or
  vcpu) is set by data-operations, shown by load-monitoring, read by database-monitoring; change it only from those readings, as a changed
  `stores:` line on its own branch, never from the compute's idle CPU. A resize of the instance needs the operator's approval.
- **A failure stops only what depends on it.** A failed step stops its lane and records the lane's later steps as not started; a step of another
  lane that needs one of them stops at once. Other lanes go on, the execution fails at the end with no finish. Fix, merge, start again with the
  same `RUN`: done steps cost one call each. A step this load runs is done only once this load finishes it.
- **A finish that fails fails the load**: the state file has `finish stopped: links rc=<n>` (or `lookups`) and no `chain done`; the log is
  `chain-<RUN>-links.log`. Fix it and start again: done steps cost one call each, then the finish runs.

## While a load runs
- **One scheduler per run label.** A second `load_jobs.py --auto` on the same label doubles every step: look for one (`ps`) before starting one,
  and stop it before its steps.
- **Read status inside the worker container**: `docker exec <worker> python /app/skills/data-operations/scripts/load_jobs.py --status --json
  --run <RUN>`; `docker exec <worker> ps` and `/proc/<pid>/io` show process work. Read the database with `database-monitoring` (`summary` and
  `locks` every check, `logs` after a database error). Mask the instance's hostname and addresses in `lsof`, `ps` and `sample` output.
- **Test the container runtime every two minutes** with a bounded `docker version`; a runtime that stops answering freezes the worker. Restart
  it with `orbctl stop`, then `orbctl start` (`orbctl restart` restarts Linux machines, not the Docker engine) and start the load again with the
  same label: a restart loses only the step in flight. Check the VM's memory ceiling against what runs in it and turn off pausing the VM on sleep.
- **A step with no CPU, no session and no rows may be waiting, not stalled.** The mastering lease serializes steps that write the same masters.
  Read Bookkeeping's open runs and leases (`bookkeeping.pipeline_run` not complete, `bookkeeping.lease`) and the working sessions
  (`db_monitor.py sessions`); stop a step only when nothing holds what it waits for. A silver step may be uploading: a session `idle in
  transaction` (`ClientRead`) with little client CPU is the next batch waiting on the upload, not a lock; measure both ends before adding workers.
- **Mastering progress is read from MDM** (the worker login, a read-only transaction, schema `mdm`): `mastering_delivery` (`records`, `deferred`
  per `source_code`) against the file's `record_count`. Rows written a minute is no measure of it.
- **`readiness.py` beside a load is read-only in effect**: it fails QUIET and leaves the passing record in place. `mdm build-lookups` and
  `mdm clear` refuse while Bookkeeping holds a running run of a mastering target: resume it, never skip the check.
- **A scheduler that "stopped" has usually finished everything it could**: it names the failed steps and what waits on them. Fix the cause
  and start it again.

## The shortest time to load everything
- **Every lane starts at once** (see above); a cap lets a lane hold a slot while it waits on a lane still queued.
- **A step stopped at its deadline leaves no worker running.** Each platform command runs in its own process group, and a deadline or interrupt
  stops the group. After any stopped step, look for workers whose parent is gone (`ps -eo pid,ppid,etime,args` in the worker container,
  parent 1) before starting it again: a leftover merges beside the next attempt and every retry stops on `UniqueViolation` on `mastering_file_pkey`.
- **A dead run's wrapper that is still alive keeps waiting on the old execution**: stop it before starting again.
- **A forced load reprocesses every document of every job**, so its time is the whole of the lanes: plan its window from the last forced run's
  longest chain.
- **The finish takes at most six minutes** (`--finish` builds the links tables, `master_binding` and `set_aside`; the operator's bound): a longer
  one is a defect. Time each phase before changing it; sample a native step (`sample <pid> 30`) before reading its code; write a table move
  inside one database as one statement, never through Python; keep of each record only what the result reads.

## Stopping loads
- Stop the scheduler first (it would start the next step), then its step processes. The state file keeps every done step.
- Aborting the Step Functions execution does not stop work already handed to the worker: list the worker container's processes, end the lane
  process (`load_jobs.py`) and the engine process (`kill -9` when `TERM` is ignored), and check the list is empty apart from the activity worker
  and exporter. Stop the watchers too. A step stopped mid-bundle redoes that bundle on restart; keep the run's bundle folders.

## Run files
A load writes each bundle's prepared files under `<manifest root>/load/<source>/<target>/<run>/bundle-NNN` and deletes them once the bundle's run
is verified complete. Only a run that stopped keeps its files, so it can resume; files kept with nothing that refers to them fill the disk
until the readiness disk check fails.
