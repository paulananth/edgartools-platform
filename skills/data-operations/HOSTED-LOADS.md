# Hosted loads: the mechanics both loads share

Read before starting or resuming a load on the hosted instance. Each rule is a cause met on a real load. Which load it is decides the page to read first:

| Load | When | Page |
|---|---|---|
| One-time | A fresh or reset store, a new source or subpipeline, the first full load | [HOSTED-LOAD-ONETIME.md](HOSTED-LOAD-ONETIME.md) |
| Daily | An initialized store that has loaded once: each delivery cadence, changed files only | [HOSTED-LOAD-DAILY.md](HOSTED-LOAD-DAILY.md) |

This page holds what both share: **the gate**, **where a load runs**, **how it behaves**, **while it runs** and **stopping**.

## The gate: nothing loads until the infrastructure is ready and tested
`scripts/readiness.py --stores <stores folder>` writes `readiness.json` only on a full pass (the folder is required, or
`STORES`; there is no default); `load_jobs.py` refuses to start, resume or finish without it. A disposable store (`local-test-stores.py up`)
is read with `--disposable`: it has no hardened loader role, Snowflake mirror or reader login, so `GUARDS`, `COMMIT`, `ACCOUNT` and `MIRRORED` are not asked. `REFERENCE` and `REGISTERED` ask for what the installed rules declare: a platform with no ark declares no code set, source or Dataset Contract, so it needs none. `--plan`, `--list` and `--status`
do not start a load. `--catalog-status` bypasses the load gate but publishes to
the catalog; use it only for the separate authorized publication.
A pass belongs to one store generation and one day. Hosted readiness counts
only from the loader image's own first state, not the Mac's check.

The gate holds only operations controls: a fact about the live stores, logins or mirror that the build cannot fix and that a load
cannot cheaply discover for itself. Build-time controls are not re-checked here: that the code is `main`'s (the image is built only from a main commit, and a deploy takes only such an image), that the skills' commands resolve, the engine loads and the image holds the rules
and sources (the engine tests and the image's smoke run), and the task's disk and CPU (Terraform). The access audit is not a load control: it runs on
its own and on every access change (access-audit skill). A missing or unreadable capture is not a gate check: its subpipeline
stops at its first attempt, naming the file, and the subpipelines that wait for it stop with it.

The checks: the loader's store is an instance of the Snowflake account the load signs in to (`ACCOUNT`, read as the mirror
operator, so a worker file or logins secret naming a former account's instance stops the load); the loader holds its connection limit, memory ceiling and timeouts; RDM holds its codes and silver a table per spec; no load runs and the loader has no load session (a session a load tagged `chain-<subpipeline>`; a status read with the same login is none); every duty file's login connects to its databases; the run's state file is this store's; the merge
policy, every Dataset Contract and every worker profile are registered and granted; the managed mirror holds exactly its listed tables; the merge rules of this commit are deployed and each silver table is held with this commit's spec (`COMMIT`). A fact that
cannot be read is a failure: fix what it names and run it again; there is no switch to skip it.
- **`REFERENCE` fails (silver holds fewer tables than specs):** a spec merged to `main` is registered in the hosted store by
  `bash infra/scripts/deploy-silver.sh ~/.config/bezalel/hosted/deployer.env` (it prints table names only; an unchanged spec prints
  `unchanged`). Run it from a worktree synced with `uv sync --extra mdm --extra s3`.
- **A load stops with `silver.<table> holds another spec`:** a changed silver spec (a column or a definition) is registered before the
  load by the same `deploy-silver.sh ~/.config/bezalel/hosted/deployer.env`; a load creates and changes no table.
- **`MIRRORED` fails with `missing:` tables:** the record lists tables the mirror lacks. Register their specs first (they must exist
  in `data`), then add them by [Add a table to the existing mirror](../data-platform/HOSTED-MIRRORING.md#add-a-table-to-the-existing-mirror).
  A source that adds specs therefore ends with both steps before its hosted load.
`MIRRORED unreadable (Snowflake error 090073)` is a resource monitor over its quota (`snowflake_resource_monitor` of the Snowflake access root;
`SHOW RESOURCE MONITORS`, its `level` column): an account administrator raises `monthly_credit_quota`, or the load waits for the monthly reset.

## Bring the store in step with the commit

The store, the loader image and the checkout are one commit. Before every hosted load, from a checkout of the newest `main`
(it refuses any other): `.venv/bin/python skills/data-operations/scripts/sync_store.py`. It deploys the merge rules, registers
each silver spec the store holds differently, a definition's wording included, and checks again; it changes nothing when
nothing is behind. A spec the store refuses stays behind and the command fails: that change needs its own plan, not a load.
Check the store only through this command or the gate, which assemble the rules from the checkout first: an assembled copy
left from an earlier commit answers that nothing is behind.

## Before a load starts
- **The engine must match the code.** A Rust change reaches a load only after `readiness.py --build-engine`. A subpipeline that fails with a missing
  method or an unknown normalizer on today's `main` is a stale engine, not a data fault: rebuild, then run the gate again.
- **The load checks its captures itself.** Its `Begin` step reads every captured document of the named subpipelines with the source's own contract,
  and checks that no two deliveries of one share a rank, and that each quarter or month ranks above the one before it (else an
  older period's values would replace a newer one's), before anything is written. It refuses the load with the document and the next step to
  take; do that step and start the load again. A folder that passed is remembered until the loader, the rules or its receipts change, so only new ones are read. A capture in S3, and a source
  read as a stream or with lookups, is not checked, and that never means it passed. The daily capture runs the same reading on each day it
  completes (`refused` in the day's line); `scripts/capture_reads.py --source <source> <capture folder>...` runs it by hand.
- **Settle an unreadable document.** Capture its date again into another folder. Other bytes: the first capture was cut short, so load the new
  folder in its place. The same bytes: the provider filed it broken, so put its sha256 and the reason under `set_aside` in the source's
  `inputs.yaml`; every load leaves out that one document and says so. A run that stopped on it still holds it: `bezalel bookkeeping abandon` it first.
- **A load that ends at once after a reset has read a stale state file.** The state file's `chain store` line names the store and the database's
  generation; a file with an old marker, or none, is set aside (kept, renamed). A load that ran no subpipeline and printed `chain done` is the sign.
- **`BEZALEL` names the executable** (`.venv/bin/bezalel`), never its folder ("Permission denied" on every subpipeline).
- **Mount every folder a run's documents live in.** A run driven again reads its frozen rules and input manifests from the manifest root
  (`BOOKKEEPING_MANIFEST_ROOT` in `worker.env`); unmounted, the engine says "Corrupt control document": check the mounts first. The logins and
  captures are mounted read-only; the stores folder, `LOGS` and the manifest root are written. A forced or killed load leaves unfinished
  runs, which the next default load drives first, with the same mounts.
- **Never start a hosted run that is expected to fail** (operator). A run answers a question only after the cheap checks pass:
  `load_jobs.py --closure` names the subpipelines; `{"steps": [...], "prerequisites": true}` passes readiness and the waits; the change's
  tests pass; it is merged and its image is the one the machine runs. A failed run's cause
  is read from its logs, its state file and its stored records, never found by running it again. When the log does not name the cause,
  fix what the log lacks (an error that names no key), reproduce the failure locally, and run again only with a changed image. A run
  made to see what happens is a waste, whatever it costs.
- **"Contradictory publications" is read from the stored revisions, not by running again.** Count the source's records by their `revision`
  (MDM's source records, in `bezalel/mastering/schema/`, the revision a key of each record's body) with the reader login: a revision that already holds records whose content the
  current rules no longer produce is the one to raise above, in the delivery's `revision:` of `inputs.yaml`; a pattern input's `revision:` is a floor under every folder's own, so a later folder's higher revision stays higher.
- **An older day captured late must not outrank a newer one.** A daily folder states its capture time as its revision. For a source whose documents
  are filings, `day_ranks_from: <revision>` in its `inputs.yaml` ranks each folder captured from there on by the day in its name; a source whose
  capture is the provider's state at that moment (a company's submissions) keeps the capture time.
- **Diagnose a failed run from stored records only when needed.** Use the
  [reader duty](../data-platform/CONNECTIONS.md#database-connections-and-duties)
  for source-scoped shapes and counts, with a 60-second statement limit;
  never return record values. A run under changed rules loads new files only;
  the files already loaded keep what the rules they ran under gave them until a forced load.
- **Nothing else runs beside a load.** One load at a time (Step Functions' own record; no lock file). Never start `load_jobs.py` on the Mac
  beside the worker. A plan or smoke run before a load repeats readiness and is skipped.

## Where a load runs
A load runs in the loader image, never in a checkout. The build owns the image: `.github/workflows/loader-image.yml` builds it from each `main` commit, beside CI and
without waiting for it, and publishes it to both registries; a load only reads it.
- **On AWS (a whole load, and any large write):** one execution of the `edgartools-prod-load-run` state machine, started from anywhere, with no checkout
  and no Mac:
  `aws stepfunctions start-execution --region us-east-1 --state-machine-arn arn:aws:states:us-east-1:690839588395:stateMachine:edgartools-prod-load-run --name aws-<date ET>`.
  The execution's name is the run's label (lowercase letters, digits and hyphens; never one used before). Optional `--input` JSON: `steps` (taken by the lanes at once; `"inlanes": false` runs them in order), `inlanes`,
  `prerequisites`, `force`, `files` (a list of captured file names, with exactly one step in `steps` and no `prerequisites`: it loads just those, each from the newest folder whose receipts list it, and stops on a name no folder lists or its target does not read; such a run is not that step's load, so publish no catalog status for it), `finish` (default: true for every lane, false with `steps` or `prerequisites`); `{"prerequisites": true}` checks every subpipeline, read only, and
  `{"steps": ["<subpipeline>"], "prerequisites": true}` one subpipeline. Each AWS task starts with an empty state file, so named `steps` start only with every subpipeline they
  wait for named before them (`waits_for` in `rules/load-jobs.yaml`): build the input with
  `load_jobs.py --closure --subpipelines <subpipeline>,<subpipeline>` (read only; run as "In a checkout" below says), which prints the `--input` JSON naming
  them and every subpipeline they wait for, in order. A subpipeline whose input is already loaded finishes with no documents. The execution refuses a second load (another execution, or a load task still running), starts one
  16 vCPU, 32 GB ARM Fargate task, waits for its worker, runs the load state machine, and stops the task however the load ended. It holds no
  provider identity (captured files only). It costs about 0.65 USD an hour and stops itself after `max_hours` (24).
- **An AWS load reads the captures where they are**, under `s3://<bronze>/load/captures/` (`CAPTURES`): each object as it is needed, checked
  against its receipt. The task copies no capture; a large file is on its disk only while it is read. Never add a step that copies the captures first
  ([never copy without a check](../testing/SKILL.md#never-copy-without-a-check)). A loop over many captured objects reads them ahead, 32 at once
  (`Artifacts.ahead`): in region one read takes about 50 ms, so tens of thousands read one at a time take an hour. A subpipeline whose units are one file each
  (`units: {each: file}`) reads one object a unit, as many at once as it has workers.
- **An AWS load's log is in CloudWatch and nowhere else** (`/edgartools/prod/load`, kept 30 days): the worker's stream holds each task's output and
  the state file's lines, the `keep` stream every line of the state file, each subpipeline's log and the loader's error log under the file's name, database
  addresses and secrets hidden. Nothing a load writes goes to the bucket. A task lost mid-run cannot resume its unfinished runs: start the load again
  under a new name (a load is idempotent; each subpipeline carries on from what its store already holds). To stop one, stop the execution: its task ends
  itself within about two minutes (`aws ecs stop-task` ends it at once).
- **On this Mac:** `infra/load-pipeline/load.sh [--prerequisites] [--finish] [<subpipeline>...]` pulls the image, starts Step Functions Local and one
  worker, runs readiness, then every lane and the finish. Stop OpenMetadata first: its stack (about 1.3 GB of heap) and the lanes share the container runtime's memory.
- **Both:** no subpipeline names means every lane at once, then the finish. A load runs no prerequisite check: its first state is readiness. `--force` (never with
  `--prerequisites`) is force publish for every job of the run, with one time and one revision per job; it gets its own fresh label; run it only when the operator names
  it, and say the estimate against the 2-hour window first. Restart a forced load with `--force <the subpipelines left>`: it runs only those, and a forced load that names none repeats every job in full (on AWS the named subpipelines include those they wait for, which are forced again). `LOAD_DEADLINE_HOURS` (default 2) is the operator's window: a miss is reported once, never a stop.
- **Last, unless a prerequisite check, the load refreshes the mirror** so Gold reads it at once; a refresh that fails leaves the load done.
- **The catalog and Grafana are on the Mac, and no load depends on them.** After a load, `infra/load-pipeline/aws-catalog.sh <run>` publishes each
  done subpipeline's status (it reads the run's log from CloudWatch into a folder it removes). An AWS run's documents are on its task's disk while it runs; the
  keeper puts them in the bucket's `load/manifests` when the task ends, and `aws-catalog.sh` maps their addresses there (`BOOKKEEPING_ARTIFACT_MAP`),
  so the Mac reads them; locally, `load_jobs.py --catalog-status` publishes both.
  During an AWS load, `aws-monitor.sh` shows it in Grafana (`load-monitoring`, "Where the exporter runs").

## Deploying the machine (`aws-deploy.sh`)
- **Run it from a checkout of the merged commit it names**, never from a stale checkout: Terraform plans the files in front of it, and a stale tree plans the old machine.
- **A new image can change a silver spec the store holds.** Before pointing the machine at it, list the specs changed
  since the deployed commit (`git diff --name-only <deployed> <new> -- 'sources/*/silver-*.yaml' 'rules/silver/silver-*.yaml'`)
  and register each as the silver owner; a load stops a subpipeline whose spec differs.
- **The image is in ECR first** (`image-status.sh`); when only GHCR holds it, `publish_image.py <full commit>` puts it in ECR.
- **An image update copies the current task definition**: a setting a revision lost stays lost in every later image update.
  Only a Terraform deploy of the load machine puts it back; check the revision's setting after the deploy.
- **A secret restored from deletion, or a task definition made by `aws-image.sh`, is outside Terraform's state** and the apply tries to create it again ("already exists"): `terraform import` each (the secret by its ARN, the task definition by its latest revision), plan again, and apply only a plan whose changes are the ones intended.
- Never pipe `terraform apply` to a command that can close early (`head`): the apply is cut short.

## Run named subpipelines on AWS: the whole recipe
The loader's logins secret is scheduled for deletion between loads, so a run is: check, restore, point, start, wait, read back, schedule deletion.
1. **Check.** No execution is running (`aws stepfunctions list-executions --state-machine-arn <edgartools-prod-load-run> --status-filter RUNNING` is empty); two loads at once need the operator's word.
   The subpipelines' input is captured (`load_jobs.py --list`), and `load_jobs.py --closure --subpipelines <subpipeline>,...` prints the `--input` JSON with every subpipeline they wait for.
2. **Know the image.** The load machine runs the image of one main commit (the task definition's image tag `loader-sha-<commit>`). Keep it when nothing the subpipelines read has changed since that commit
   (`git diff <deployed commit> origin/main -- sources/<source> crates src rules/load-jobs.yaml`); otherwise `aws-image.sh <40-character main commit>` once its image is in ECR (`image-status.sh <commit>`).
3. **Restore the secret:** `aws secretsmanager restore-secret --secret-id edgartools-prod-load/logins`. Never print its value.
4. **Start it:** `aws stepfunctions start-execution --state-machine-arn <edgartools-prod-load-run> --name aws-<date ET>-<what> --input '<the closure JSON>'`. The name is new every time.
5. **Never wait for it in the foreground.** A run is asynchronous: `start-execution` returns at once, and no command sleeps, polls in a loop or blocks a turn until the run ends. Carry on with other work; the check is a scheduled
   wake-up or a background watcher with a deadline, and it reads `describe-execution` (status and stop date) every 30 minutes. Say nothing when nothing changed. A subpipeline given up on is [fixed and restarted without being asked](../production-support/SKILL.md#the-one-owner-and-what-it-reaches). A failed subpipeline is read from its CloudWatch log, never rerun to see what happens.
6. **Read back.** `infra/load-pipeline/aws-catalog.sh <name>` publishes each done subpipeline's quality results and status (the load never depends on it, and it prints "not published" when no catalog is configured; the finish runs no check); the mirror refresh ends the load. A subpipeline whose input is already loaded finishes with no documents: that is the proof of an unchanged rerun.
7. **Schedule the secret's deletion again** once the execution has ended and the catalog is read:
   `aws secretsmanager delete-secret --secret-id edgartools-prod-load/logins --recovery-window-in-days 30`. Record the ET times of start, end and deletion in the ticket.

## Check a load's prerequisites without loading it (read-only)
In a checkout: run `uv sync --extra s3 --extra mdm-runtime --extra mirror` once, then from the repository root `uv run --no-sync python <data-operations skill>/scripts/load_jobs.py ...`.
`--list` prints every subpipeline with its priority, source, target and capture (no store is read); `--prerequisites --only <subpipeline>` says whether its delivery folders are complete, and, for a feed that delivers a folder a day, whether today's is there; it reads no document and asks no store (a second a subpipeline); `--prerequisites` alone checks every subpipeline.
It changes nothing and needs no readiness pass. A bare `python3` fails on the missing `PyYAML`, and `uv run --no-project --with pyyaml` cannot work either: the script
imports this project's own packages, so only the project's environment runs it.
To check inside the loader image as a load would (a changed pipeline, a doubt about one subpipeline), `infra/load-pipeline/load.sh --prerequisites <subpipeline>` on this Mac, or
an AWS execution with `{"steps": ["<subpipeline>"], "prerequisites": true}`, which runs readiness first and starts the load machine's task, so use it only for a changed pipeline.
A prerequisite check that names subpipelines checks only those, in every lane.

Check and load several sources in one run by naming them all (`load.sh --prerequisites a b c`, then `load.sh a b c`). The check refuses a set whose source waits for one that is not done and not in the set (it names the pair); add the waited-for sources, or load them first. `load.sh` runs one execution at a time, so a prerequisite check or a second load cannot start while one runs. The gate's `COMMIT` check refuses a hosted load when this commit's merge rules are not deployed, or a silver table is missing or held with another spec: [bring the store in step](#bring-the-store-in-step-with-the-commit). `load.sh` cleans up when its load succeeds: it checks what stopped loads left (`load_jobs.py --clean-stopped`), runs `infra/load-pipeline/clean.sh`, which empties every verified `bundle-*` folder under the manifest folder and removes the extract cache and each loader image no container uses, and then publishes the catalog status (`load_jobs.py --catalog-status`), last because the catalog can take long to answer. The run documents, the logs and each run's check counts (`manifest/quality-<run>.json` in its bundle) stay, so a catalog that was down is told later by the same `--catalog-status` command. Nothing unverified is left behind unchecked: a load first restarts its source's open runs, and once no load runs (it refuses while one does) `--clean-stopped` releases to `clean.sh` each stopped bundle whose run Bookkeeping does not hold as running, waiting or blocked. A bundle such a run needs stays until the run is finished or abandoned. A loader never removes another load's bundle: loads of one source and target can run at once. A bundle killed with status -9 is retried by the load and resumes where it stopped. A source killed on each of its three attempts is out of memory (`docker inspect` of the worker says `OOMKilled`): the lanes of one run share the container's memory, so chunk the load. Let the run end, then load the sources not done in sets of about ten under the same `RUN`, each set holding the sources it waits for, and the heavy ones (a quarter's dataset in one document, a feed of thousands of bundles) alone or in pairs. If a lone source is still killed, lower its bundle size in the rules, or give the container more memory (Docker's setting on this Mac): never raise a worker count to speed it up. Each bundle keeps its quality results and sends the catalog nothing: `--catalog-status` publishes them.

## How a load behaves
- **A lane is a slot, never a list of subpipelines.** No subpipeline names a lane. Subpipelines are scheduled automatically by dependency and
  lane availability. **Nobody sets the number of lanes: it follows the machine and the
  work all through the load.** One more lane opens whenever a ready subpipeline waits and no open lane is idle (`another_lane`), up to one for each
  subpipeline named and 40 in all. The lane that opened takes its subpipeline only when free memory, the CPU and the store have room for it (`admit`),
  and until then no other opens: room that appears during the load is filled within seconds, and a full machine opens no more. Each lane takes the next
  subpipeline whose `waits_for` are done (`priority`, then the longest chain behind it) until none is left. A lane stands idle only when no
  subpipeline is ready: every subpipeline left waits on one under way. The longest chain of waits sets the time.
  A source's deliveries run in order inside one subpipeline, so it holds one lane however many workers it has. To load one source in several lanes, split it into parts: one input a pattern per block of dated folders (`folders: <parent>/daily-<glob>`; a glob's `[...]` class cuts a month by day), and one subpipeline a part that names its inputs with `input:` (a list). Size the blocks by the documents still to load (the receipt lines of each folder), not by the days. The patterns together name every dated folder once, a later one included: a test matches every date of a range against them. Each part states `capture_run:` as the whole source was loaded under, so a delivery loaded before the split stays loaded. Two workers a part, as many parts as lanes.
- **While more subpipelines are ready than lanes can feed, a subpipeline below priority 1 starts with its share of the workers** (the workers
  the load carries over the lanes with work), so every lane has one; a later start gets more as ready subpipelines run out, and a running
  subpipeline keeps what it started with. A priority 1 subpipeline, a one-document subpipeline and a stated count start as stated.
- **A load raises and lowers its own workers, so nobody has to watch it.** A subpipeline starts when the container's free memory covers half its
  workers and the store carries its floor, then with as many as fit (`admit` in `load_jobs.py`). A running subpipeline of more than one bundle is
  raised two workers, once (a move restarts its load), just after one of its bundles completes, while a lane stands idle (no other subpipeline this load runs can start), the machine and the
  database are not pressed, and free memory and the store carry them; never above its `max_workers` (the store's workers when it has none), and
  never after it was killed. An attempt the system kills (`rc=-9`) starts again with half the workers of that one. A limit that states a
  subpipeline's workers wins over the automatic count, but a killed subpipeline is moved up by neither. The state file says `controller moves <subpipeline> from N to M workers (<why>)`.
- **The store bounds the load, not only its compute.** The load jobs file's `stores:` entry (`LOAD_STORE`, `hosted`) carries four workers to a
  core and half its memory in `work_mem` shares, unless a limit states `store_workers`; a subpipeline waits (`waits for the store`) rather than
  overload it. A subpipeline is admitted once the store has room for half its workers (one worker for a one-document subpipeline, which then starts with all
  of its own). A priority 1 subpipeline may take the store's `priority_extra_percent` more than that limit (100 on `hosted`, so 16
  where the limit is 8), and while it still waits no subpipeline of a lower priority starts. A one-document priority 1 subpipeline starts
  once one of those is free, with all of its own, so the total can pass them (19 where its own are 8). Workers past the limit can
  pass half the store's memory in `work_mem` shares. Admission charges a running subpipeline its declared workers until two successful
  session readings from its current start, then the peak active and idle-in-transaction session count from that start. The periodic
  `workers in use` report uses the same peak after one successful reading. To explain an admission wait, compare the log with the
  charges at the time of the wait. Judge the limit over a whole load: its first minutes leave idle a
  database that later subpipelines fill. `53200: memory` is the store full: read the instance's log and metrics (`database-monitoring`). A resize of
  the instance needs the operator's approval.
- **A failure stops only what depends on it.** A failed subpipeline stops the subpipelines that wait on it, however far; its lane goes on with other ready
  subpipelines, and the execution fails at the end with no finish. Fix, merge, start again: on the Mac with the same `RUN` (done subpipelines cost one call
  each); on AWS a new execution with no `steps`: every subpipeline runs, leaving out what the Change Journal holds, then the finish. A subpipeline this load
  runs is done only once this load finishes it.
- **A finish that fails fails the load**: the state file has `finish stopped: links rc=<n>` (or `derived`) and no `chain done`; the log is
  `chain-<RUN>-links.log` in the CloudWatch `keep/keep/<task-id>` stream. Each links phase logs its start and cumulative elapsed time.
  Compare adjacent timestamps to locate the slow phase before changing the build. Set-aside timing separates contract lookup,
  identifier reads and formatting, and snapshot writes. For slow PostgreSQL reads, compare the assertion cursor with the set-aside source lookup and body read.
  The classification-source partial index serves source discovery. Check its plan after applying the MDM schema before attributing snapshot time to that lookup.
  Run the finish after the load has drained and while no other load is writing deferred records to the store. Use the load execution status and `links rc` to tell whether it finished.

## Adjusting a running load

**Scaling up comes first; scaling down needs a valid reason**. While subpipelines wait and the database and the task have room, raise.
Lower a count, hold a lane or drain only for evidence that holds: the database busy in two readings running, an error that names a full
resource (`53200`, out of connections), a failure that more workers repeat, or the operator's word. Never lower on one busy reading, or on a
guess. `load_limits.py` refuses to scale anything down without `--reason`, and the state file shows it.

The load reads its limits while it runs, so a change takes effect within about a minute, with no build, deploy or restart. On AWS they are one
parameter (`scripts/load_limits.py`, `PARAMETER`; a standard parameter, which AWS does not charge for); the next load reads them too, so
clear what was meant for one.

On this Mac they are the file `limits.json` in the load's logs folder (`load.sh` names it in `LOAD_LIMITS`, which the worker reads), and the
same command sets them with no AWS login: `LOAD_LIMITS="$LOGS/limits.json" load_limits.py set --step <subpipeline>=8`. Without `LOAD_LIMITS` the command
uses the AWS parameter.

| To | Command (`uv run --no-sync python <data-operations skill>/scripts/...`) |
|---|---|
| Read the limits | `load_limits.py show` |
| Set the database's workers | `load_limits.py set --store-workers 10` (lower than now: with `--reason "<why>"`) |
| Hold the lanes down | None is needed for more lanes: they open by themselves. `load_limits.py set --lanes 6 --reason "<why>"` caps the lanes at work, in the load running too; a lane at work finishes its subpipeline first |
| Set a subpipeline's workers | `load_limits.py set --step <subpipeline>=4` (`--unset-step <subpipeline>` returns it to the load jobs file) |
| Hold a lane, then let it go | `load_limits.py set --pause 3 --reason "<why>"`, `load_limits.py set --resume 3` |
| End the load after the subpipelines under way | `load_limits.py set --drain --reason "<why>"` |
| Back to the load jobs file | `load_limits.py set --clear` (with a reason where that lowers anything) |
| Scale the database's workers and the lanes from CPU | `load_scale.py <run>` says the change; `--apply --minutes 120` makes it every ten minutes until the load ends |

- **The board's Worker limit is the smaller** of the database's workers and what the compute carries (`load_worker_budget`, its `limit` label `store`, `memory` or `vcpu`): a database limit above the compute's changes nothing.
- **A subpipeline's new count** is taken at its start, or, for a running subpipeline, just after one of its bundles completes: its load restarts and carries on.
  A subpipeline of one document or one bundle keeps the count it started with. A subpipeline is moved up only to a count its restart will be given, inside
  the task's free memory and what the store can still take, and its restart never waits. A stated count is held to what the store carries (the
  subpipeline's own count where that is more). In a forced load a restarted subpipeline prepares every document again: move one only when the gain covers
  that.
- **A paused lane** takes no further subpipeline and gives back one it had not started; the subpipeline under way finishes. **Drain** starts no subpipeline in any lane: those left say `stopped: not
  started, the load is draining`, and the load ends failed, with no finish and no mirror refresh. A new execution loads what is left, and a forced
  one forces again every subpipeline it names, so pause a lane to hold work and drain only to end it.
- **The state file says what took effect** (`limits applied: version N: ...`). A value with an unknown key, or a lane that is no positive number, is refused and the last
  limits stand. A limit of a subpipeline the load jobs no longer name (renamed or split) is left out, the rest apply, and the line says `ignored <name> (no such subpipeline)`;
  the next `set` drops it from the file.
- **`load_scale.py`** raises the database's workers by two, to at most 16, and a stated `lanes` cap by two, whenever that limit holds subpipelines back, no reading shows the database
  busy, its CPU is at least 25% idle and the task is under 85% of its CPU and memory. More workers put more lanes to work, and fewer let fewer take a subpipeline. It lowers the workers by two only when both of the last two
  readings are busy (CPU under 15% idle, disk wait over 15%, or three sessions waiting on locks), and writes both readings as the reason. Set
  `MONITOR_SNOWFLAKE_CONNECTION` and source the reader's env file first. It runs outside the load: with no one running it, the load keeps its
  limits as they are.

## While a load runs
- **One scheduler per run label.** A second `load_jobs.py --auto` on the same label doubles every subpipeline: look for one (`ps`) before starting one,
  and stop it before its subpipelines.
- **Read status inside the worker container**: `docker exec <worker> python /app/skills/data-operations/scripts/load_jobs.py --status --json
  --run <RUN>`; `docker exec <worker> ps` and `/proc/<pid>/io` show process work. Read the database with `database-monitoring` (`summary` and
  `locks` every check, `logs` after a database error). Mask the instance's hostname and addresses in `lsof`, `ps` and `sample` output.
- **Check local runtime liveness on a stall** with a bounded `docker version`.
  A deterministic two-minute probe can detect a runtime freeze; routine agent
  checks stay at 30 minutes. If the runtime is confirmed down and restart is
  authorized, Data Operations uses `orbctl stop` then `orbctl start` and resumes
  the local load with the same label. `orbctl restart` does not restart the engine.
- **A subpipeline with no CPU, no session and no rows may be waiting, not stalled.** The mastering lease serializes subpipelines that write the same masters.
  Read Bookkeeping's runs not yet complete and its resource leases and the working sessions
  (`db_monitor.py sessions`); stop a subpipeline only when nothing holds what it waits for. A silver subpipeline may be uploading: a session `idle in
  transaction` (`ClientRead`) with little client CPU is the next batch waiting on the upload, not a lock; measure both ends before adding workers.
- **Mastering progress is read from MDM** (the worker login, a read-only transaction, schema `mdm`): the merge's progress per file and source, declared in `bezalel/mastering/schema/` (records and deferred
  records) against the file's `record_count`. Rows written a minute is no measure of it.
- **`readiness.py` beside a load is read-only in effect**: it fails QUIET and leaves the passing record in place.
- **A scheduler that "stopped" has usually finished everything it could**: it names the failed subpipelines and what waits on them. Fix the cause
  and start it again.

## The shortest time to load everything
- **Every lane always takes a ready subpipeline** (see above): only the waits between subpipelines hold work back, so shorten the longest chain of waits.
- **A subpipeline stopped at its deadline leaves no worker running.** Each platform command runs in its own process group, and a deadline or interrupt
  stops the group. After any stopped subpipeline, look for workers whose parent is gone (`ps -eo pid,ppid,etime,args` in the worker container,
  parent 1) before starting it again: a leftover merges beside the next attempt and every retry stops on `UniqueViolation` on `merged_file_pkey`.
- **A dead run's wrapper that is still alive keeps waiting on the old execution**: stop it before starting again.
- **A forced load reprocesses every document of every job**, so its time is the whole of the lanes: plan its window from the last forced run's
  longest chain.
- **The finish runs two builds together, once every load is done: the derived tables (`silver derive`: a derived table may read masters that other loads make; the builds that share a partition run together a batch of companies at a time, and the finish starts one
  worker process a core, as many as the memory free carries at 1.5 GB each) and the links tables with the master binding and `set_aside`.** Each reads the stored records and writes tables of its own, so none waits for another; `run_report.py` gives each one's seconds and exit. The links are built whole at every finish, about 7 minutes on the full store. A batch may empty its companies' rows, so a whole rebuild (`silver derive --all`) whose rule gives a table no rows from a source that holds rows empties it batch by batch and then stops at the floor check (`empty although ... holds rows`): fix the rule and rebuild, since a derived table is made from its reads. Only a snapshot is built a batch at a time; any other derived table lands whole. Its log ends with one `checks: <table>:` line for each table that has checks: the rows flagged and refused, by check, over every batch. Verify the elapsed time and
  equivalent output on a comparable hosted store. Time each phase before changing it; sample a native step (`sample <pid> 30`) before reading its code; write a table move
  inside one database as one statement, never through Python; keep of each record only what the result reads.

## Stopping loads
- Stop the scheduler first (it would start the next subpipeline), then its subpipeline processes. The state file keeps every done subpipeline.
- Aborting the Step Functions execution does not stop work already handed to the worker: list the worker container's processes, end the lane
  process (`load_jobs.py`) and the engine process (`kill -9` when `TERM` is ignored), and check the list is empty apart from the activity worker
  and exporter. Stop the watchers too. A subpipeline stopped mid-bundle redoes that bundle on restart; keep the run's bundle folders.

## Run files
A load writes each bundle's prepared files in a folder of its own, `<manifest root>/load/<source>/<target>/<run>/bundle-NNN-<id>`, and deletes
them once the bundle's run is verified complete. A run that stopped keeps its files, so a later load on the same disk finishes it. A load that
does not find a run's files (another machine, or a task that has ended) names the run, leaves it and loads its documents again. Leaving a run
does not stop it: load no source and target another machine is loading. A forced load's restarted subpipeline prepares every document again. Files kept with nothing that refers to them fill the disk until the load machine's disk is full.

**A load that succeeds cleans up** (`infra/load-pipeline/clean.sh`, run by `load.sh`): it removes the extract cache, the preparation readings,
each verified bundle's files and the unused loader images. It keeps the run documents, each run's check counts, a preparation's cached answer and
a stopped run's bundle. **Then look for debris:** measure the manifest folder. For anything large that is left, find what writes it and what reads
it. What nothing reads goes into `clean.sh`, with a test; never remove it by hand only, or the next load leaves it again. The captured source
files are not debris.
