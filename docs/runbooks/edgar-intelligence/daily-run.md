# Edgar Intelligence runbook: daily run

Operating a loaded store: a delivery's arrival, file and rule changes, sizing, progress, failure and recovery, and testing a source. The order loads run in, and what a load needs beside its capture, are in [initialize](init.md#dependencies-between-loads). Index: [README](README.md).

## Delivery availability

AWS acquisition or Step Functions supplies the files and completion evidence.
Local operations verifies the handoff; it does not download or trigger acquisition.
Bind the source/feed, delivery/publication, complete expected inventory, producer
completion evidence, observed time and content receipts. Verify the required
files exist and match those receipts before accepting a ready handoff. Keep the
verified evidence references fixed for a run and resume. Published time, observed
time and local file modification time describe different facts.

| Observation | Decision |
| --- | --- |
| Expected delivery is absent, incomplete or still downloading | Record unavailable/partial with missing counts; defer this source and its genuine dependants. Independent ready work proceeds. |
| File exists but success evidence or expected inventory is missing | Readiness is unproven. Inspect genuine retained evidence; report the missing contract if it cannot express completion. |
| Required file differs from its receipt | Block affected work and preserve the mismatch. Recover the original bytes/evidence through the existing owner or create a newly qualified delivery. |
| Approved upstream input can be produced from a ready local delivery | Run the declared local dependency through its supported path, verify it, then freeze the consumer's resulting references. |
| Relationship endpoint has not arrived | Retain the unresolved relationship with evidence; process independent facts when their required inputs are ready. |
| A run already owns this work | Resume or observe that run under its original pins. Respect current leases; do not start competing work. |

## Fresh SEC and GLEIF delivery

A daily load processes only the captures already in bronze (`s3://<bronze>/load/captures/`). It cannot load a newer
publication than those captures hold, and replaying an old capture is not fresh data. Fetching a new publication is a
separate acquisition step ([initial-and-daily-source-load.md](../../initial-and-daily-source-load.md), step 2 of the daily
sequence), run by hand with the two capture commands below. Live acquisition is not yet qualified (Issue 20 L8), so every
provider request needs the operator's permission, given in the run and recorded with its ET time.

Each daily run, in this order:

1. **Age of the captures.** Read the newest publication in each source's capture folder and its receipt time. Report
   the publication date, the receipt time and the age, per source (SEC submissions, ownership, 13F, N-PORT, GLEIF).
2. **Newer publication.** Check whether the provider has published a newer full delivery. This request to a provider
   needs the operator's permission for that request, given in the run, and it is recorded with its ET time.
3. **Capture, SEC company first.** Run both commands from the checkout, with `CAPTURES` naming the captures folder the
   load reads (`s3://<bronze>/load/captures`, or a local folder for a test). The SEC capture reads its User-Agent from
   `EDGAR_IDENTITY`, which must hold an email address: `source ~/.config/bezalel/edgar.env` in the same terminal; no
   command prints it. A capture on AWS restores the identity secret (`edgartools-prod-edgar-identity`) only for that
   capture and schedules its deletion again afterwards (30-day window), as for the logins secret. Checklist first: a checklist
   sends no request.

   ```bash
   uv run --no-sync python scripts/ops/sec_daily_capture.py --checklist
   uv run --no-sync python scripts/ops/sec_daily_capture.py
   uv run --no-sync python scripts/ops/gleif_daily_capture.py --checklist
   uv run --no-sync python scripts/ops/gleif_daily_capture.py
   ```

   The SEC capture writes one `sec.submissions.company/daily-<yyyymmdd>` folder for each business date that has none:
   the day's form index, the exchange ticker catalog and the submissions file of each company the index names, at most
   9 requests a second. The first capture names its first date with `--since YYYY-MM-DD`; later runs ask every date
   without a folder from the first captured one, a date whose index answered 404 included. `--until` and `--max-dates`
   shorten the window. An answer that is not wholly a form index stops the run; a date that stops every run is passed over
   with a `--since` after it.

   The GLEIF capture downloads each file of the latest golden copy into its own `<family>/daily-<yyyymmdd-hhmm>`, unless that
   folder is complete already: the company records (`gleif`), the relationships (`gleif.relationships`) and the reporting
   exceptions (`gleif.reporting-exceptions`). `gleif-companies` loads the newest company records, `gleif-parent-links` the
   newest relationships and `gleif-parent-exceptions` the newest exceptions, into silver. Neither capture nor load refuses a file for its size: a file too large
   for the machine fails on disk space.

   Each folder states its facts and revision in `delivery.json` and writes its receipts last: a capture that stops leaves
   no folder a load reads, and the next run takes that date again. Run one capture of a source at a time. The company and
   GLEIF loads find the folders by the pattern in their source's `inputs.yaml`. Ownership, 13F and N-PORT follow the
   company capture, each with `--source`: 13F takes two, `sec.thirteenf.filings` (the managers) and `sec.thirteenf.securities` (their holdings).

   For progress while a capture runs, use [Watch an in-flight capture](../../../skills/data-operations/HOSTED-LOAD-DAILY.md#watch-an-in-flight-capture).
4. **Verify.** Read every receipt back and compare each file's hash before the delivery check accepts it (see
   "Delivery availability" above).
5. **Load.** Run the daily load in [HOSTED-LOAD-DAILY.md](../../../skills/data-operations/HOSTED-LOAD-DAILY.md) on the
   verified captures. A delivery that fails verification is deferred with its dependants; independent sources proceed.

### What each source publishes

What the providers document, from [the research note](../../research/sec-file-lists.md) (documentation pages only; its
"unverified" lines stay open there).

| Source | The list to read | When it refreshes |
| --- | --- | --- |
| SEC filings (company, ownership, 13F, prospectus, registration) | The daily index, filtered by form type. It never reflects a later removal; the weekly full index does | Nightly from about 10 p.m. ET; Forms 3, 4 and 5 and any filing after 5:30 p.m. ET appear a business day later |
| SEC submissions per company | The submissions file, no list | Real time (under a second of processing) |
| SEC `submissions.zip`, `companyfacts.zip` | None; full history | About 3 a.m. ET nightly |
| SEC N-PORT, N-CEN, 13F, insider and Form D data sets (Financial Statement sets are monthly) | A table of files on each data-set page | One new file a period |
| SEC Form ADV adviser reports | A table of monthly files | Monthly |
| GLEIF | The full file and delta files for 8 hours, 24 hours, 7 days and 1 month; a daily ISIN-to-LEI file list | Three publications a day |
| OpenFIGI | None: an API of 25 requests a minute without a key and 250 with one | On request |
| ISO 10383 market codes | None: the current files | Second Monday of the month |

The SEC allows 10 requests a second per user across all machines, asks every request to declare a user agent, and documents
no conditional requests or compression for these endpoints.

## File and rule changes

Inventory every delivery, including unchanged files. Match stable source-defined
delivery/member identities where those contracts exist; keep physical names and
hashes as separate evidence. Compare schema/profile evidence when a delivery's
shape may differ. Do not infer business identity or deletion from filenames.

The current file selector uses **source + file key + content hash + processing
identity**. A content hash alone is not its deduplication key.

| Observation | Decision |
| --- | --- |
| Same key and bytes, and the same source and target hold a verified processing receipt | Count it as already processed. If every file is covered, report a no-op without an empty mastering run. |
| Same key, changed bytes | Select it through normal Journal filtering; keep source publication/revision semantics. A new file timestamp alone is not a new revision. |
| New name/key, same bytes | Flag a suspected rename after checking source/member identity and ambiguity. Under today's selector the new key remains eligible. Process normally unless an implemented, tested alias contract proves reuse; never forge an old key or processed receipt to skip it. |
| New name/key, changed bytes | Treat as newly selected input; use actual contract evidence to decide revision or replacement, not name similarity. |
| File vanished from a later inventory | Record the coverage difference. Apply retirement only when the source contract supplies authoritative complete-scope/deletion semantics. |
| Rule, policy, RDM or relevant shared input changed | New files load under it. Name in the change's ticket the subpipelines whose loaded files need a forced load, and route the change through the normal rule lifecycle. Preserve older running pins. Missing dependency-invalidation support is a runtime gap. |
| Columns, keys, types or meaning drifted | Profile the difference and route to onboarding/refining-rules/data-quality as appropriate. Hold affected processing rather than silently repairing its mapping. |

Normal runs leave forced replay off. The selector is per file; reprocessing a
changed multi-record file does not imply every row became a new identity.

**Prove an unchanged rerun.** Count the rows of every table of every store (MDM, Bookkeeping, Change Journal, silver,
RDM, Rules) and the highest golden record change number, run the same load jobs again with its own log folder (the run's
state file is read for `waits_for`, so copy it there), and count again. Every subpipeline should print `0 documents loaded`,
and no table should change. Read a difference by what wrote it: a Bookkeeping run and its unit rows mean a subpipeline loaded
files, so find why the Journal did not skip them. Counts show inserts and deletes only, not an update to a stored
row, so the change number covers golden records. Do not include `--finish`: it rebuilds the derived tables and the links table on purpose.

## Resource sizing

Size at the execution boundary: a Mac host's CPU/RAM does not describe a
container's allocation, and server connection limits do not describe its free
budget. Read available resources and active runs before each new dispatch.

Read the machine before adding a load: a load average above one and a half times the cores, or memory short (under a tenth free, or swap over three
quarters used while under a quarter is free), means every running load slows (`load_jobs.py --auto` checks both before each start). Memory is the
limit on a small machine, not the cores.

Record the ready backlog's file count and compressed/expanded byte estimates,
measured peak memory per unit, worker throughput, temporary/output
disk needs, connection consumption and other agents' reservations/current work.
Use source/stage measurements from comparable verified runs; distinguish a
measurement, estimate and unknown. Existing qualified early-unit measurements
may refine the estimate; an invented speedup or unqualified sample is not proof.

Choose concurrency no larger than the tightest CPU, usable-memory,
database-connection and declared-worker budget, including verification and
parallelism inside each worker. Choose bundle sizes within the existing supported
contract bounds. Keep headroom based on observed pressure and shared use. When
measurements are unavailable but one unit can safely fit, begin with the capacity profile's floor of workers
and conservative bundles, then scale a long load within the profile's range. If even one unit cannot fit or fit is
unknown, wait/report the missing estimate; do not force it or reject the source.

A slow bundle on a hosted store is waiting on a lock, paying round trips (tens of milliseconds a statement) or computing.
Find which before adding parallelism, in this order: sample the sessions (who waits on a lock, and how old the holder's
transaction is); time one batch alone in a transaction rolled back; count one bundle's statements on a disposable local
store with statement logging (`log_statement = 'all'`, the log streamed to a file while the load runs, since Docker keeps only its last few log files; `<data-operations skill>/scripts/count_statements.py --log` groups them by shape and by database). At `unit` grain most of a bundle's statements are Bookkeeping's (a claim, status
read and report for each unit); a target at `grain: run` pays none of them ([bookkeeping](../../../skills/bookkeeping/SKILL.md#grain-how-much-bookkeeping-a-target-uses)).

`--workers` is the processes on each step, at either grain. A step's units run that many at once; a step with fewer
units than workers hands each unit its share, and a merge deals its batches out to that share (a one-file
publication merges on all of them). `--bundles` runs several bundles at once. A merge that joins stored golden
records or creates one by an identifier runs beside the others of its entity type; one that merges two, or creates by an exact name,
holds the entity type lock alone, so before scaling a merge, sample its sessions: processes waiting on the lock gain nothing from
more of them. Time one batch alone before blaming a lock: its statements inside a transaction rolled back (nothing is
written), then the same batches beside each other; a load far slower than the batches alone is contention, not work.

Increasing `workers work --limit` changes the work bound of that invocation; it
does not itself create parallel workers. A frozen source execution setting cannot
be silently edited to increase parallelism. If a supported path cannot divide
an oversized file/unit safely, report that capability gap for implementation.

When memory, disk or connection pressure rises, reduce new dispatch, let current
transactions finish or follow supported recovery, and re-evaluate. Preserve all
remaining input in the backlog. Do not stop the shared server, reset another
agent's state, create another permanent server or change platform limits to hide
contention. Resource planning creates no new scheduler or resource-lease store;
Bookkeeping/destination leases remain authoritative.

## Capacity: the workers follow the compute

A subpipeline's workers are bounded by the compute it runs on, never by a fixed number. `load_jobs.py --capacity <name>` picks
a profile of `rules/load-jobs.yaml`:

| Profile | vCPU | Memory | Workers a subpipeline can carry |
|---|---|---|---|
| `aws-small` | 0.5 | 1 GB | 1 to 2 |
| `aws-medium` | 1 | 4 GB | 1 to 4 |
| `aws-large` | 2 | 8 GB | 1 to 8 |
| `local` | this machine's cores | half its memory | measured |

The three AWS rows are the ECS tasks of the production Step Functions state machines (`edgartools-prod-small`, `-medium`,
`-large`). A worker is sized at half a gigabyte, and four share a vCPU because a worker waits on the database much of the
time. A larger task is a new profile; its workers follow with no change to the code. How many subpipelines run at once is the
Map state's `MaxConcurrency` in AWS (one in the production state machines today, so raise it deliberately: each running
subpipeline opens its own database connections, and the hosted instance allows 500) and `--slots` on a machine.

## Contention: find the tier, then change the design or the scale

A slow load has one saturated tier. Throttling hides which, so it comes last.

1. **Measure each tier** (`load_jobs.py --auto` reads the first two every cycle and acts on them):
   - the machine running the loads: load average against its cores, and memory free (swap used only beside it);
   - the database, as the reader login: sessions active, sessions waiting on locks and the longest wait, connections
     against the limit;
   - the source: how fast one reader opens a file.
2. **Remove a shared hot spot by design** when the database is the tier that waits on locks:
   - merges of one kind of master data that join stored records take turns by the engine's own lock; merges that only
     create by an identifier run side by side, since each new identifier value is claimed under its own lock and read
     again;
   - a lock held for a step instead of a transaction, or one lock taken where a lock per value would do, is a defect in
     the engine: fix it there, not by running fewer loads;
   - keep a unit of work (a bundle) small and committed in order, so a lock lasts one transaction.
3. **Scale the tier that is saturated:**
   - the machine running the loads: run them where the capacity is (production runs the same loader on AWS, so a laptop's
     rate is a local figure);
   - the database, when its CPU or connections are the limit and its lock waits are not: resize the hosted instance
     (an approved, billable change; see aws-snowflake-operations). More compute does not shorten a lock queue;
   - connections: fewer, wider workers, or a pool.
4. **Throttle last:** a running load's workers change only by its limits ([data-operations HOSTED-LOADS](../../../skills/data-operations/HOSTED-LOADS.md),
   "Adjusting a running load").
5. Record the readings, the change and its effect in the ticket.

## Progress, failure and recovery

A subpipeline that stops keeps the errors of that attempt in `chain-<RUN>-<subpipeline>.log.attempt-<n>.errors` (the stores folder's
`load-errors.log` is shared by every lane and run, and rotated at 10 MiB: the last rotated file is `load-errors.log.1`, older
ones `.2.gz` to `.5.gz`; at each rotation the files past five, or older than 30 days, are removed), and a subpipeline whose same failure comes back unchanged stops at once: a
retry cannot change it. Read the subpipeline's own errors file first.

Report a running load from `load_jobs.py --status --run <RUN>` (use the exact label passed to `load.sh`; the output names it). Report
progress, rate, processes, database sessions and a verdict for each subpipeline; see the data-operations skill. Never report it merely as "running".

Diagnose as the reader login (`reader.env`): it shows sessions, locks and waits and reads no table. A subpipeline that needs the
owner or a runtime login to be understood is a gap in the reader, to fix there.

Use current CLI help and [Bookkeeping recovery](../../../skills/bookkeeping/RECOVERY.md).
Representative inspection commands are:

```bash
bezalel bookkeeping runs --limit 20
bezalel bookkeeping status <run-id> --limit 100
bezalel bookkeeping leases <run-id> --limit 100
bezalel change-journal events --run-id <run-id> --limit 20
```

These queries have bounded listings; a short listing does not account for the
whole source. Use full state counts and delivery inventories for reconciliation.

### Find the last run

For a last-run question, resolve source, target and environment. Inspect
source-specific load logs and manifest evidence, preferring successful completion
summaries over modification times. Report times in local ET. Verify with
`bookkeeping status` in the load's private store: complete, every unit verified,
no pending delivery. `bookkeeping runs` is unfiltered and bounded; absence is
not proof. If a historical log ID is unknown to the current store, report only
the logged result, not current verification. Do not replay or force to answer
when a run last completed.

#### Examples: SEC Company

- The target is `sec.company` / `mastering` in hosted MDM (Snowflake Postgres),
  not Gold or `sec.company-facts`.
- An AWS load's log is in CloudWatch (`/edgartools/prod/load`). For a load on
  this machine, search `~/.local/share/edgartools/load-logs/` and
  `~/.local/share/edgartools/hosted-prod/manifests/load/sec.company/mastering/`.
- Use the same private store environment as the load; never print connection URLs.

| Observation | Decision |
| --- | --- |
| A worker's report is refused | The lease lapsed while it worked, so the unit waits again. Run the worker again; after expiry use supported reclaim/reconciliation. |
| Worker failed, interrupted, or lost an acknowledgement | Inspect the retained run and destination effects; resume through the existing engine with original pins and idempotency keys. |
| All work verified, Journal delivery pending | Recover delivery through its owning producer; retry the same event/envelope and verify the receipt. Do not rerun completed merges or declare the run complete. |
| Explicitly invalidated required input | Stop affected work, preserve history/progress, and use the approved correction path. Ordinary supersession is different. Missing live enforcement is reported, never assumed. |
| Nothing changed | Reconcile considered = selected + already processed; selected = 0 starts no new mastering run. |
| Monitor window expired or user stopped the operation | End the watcher, retain resumable evidence and state the remaining work and next invocation. Do not abandon a hidden watcher. |

Completion requires full declared work verified, required deliveries acknowledged,
and source input outcomes reconciled, including pending/deferred/rejected records
and waiting relationships. Counts and destination readback establish completion;
CLI exit zero alone does not. Required destination publication is included when
the selected target declares it; no omitted stage is silently treated as done.

## Test and clear a source run

A test proves **Install and enable one source** on the **test** instance from
[data-platform setup](../../../skills/data-platform/SKILL.md#0-setup). Select its connections through
[Connection URLs and environment](../../../skills/data-platform/SKILL.md#connection-urls-and-environment),
not a production container.

Run one source through install, enable and its wired `rules run`. The test
passes only when `bezalel bookkeeping status <run_id>` shows
`run.state` `complete` and every declared unit verified. Record the source,
feed, target, version and run id in the source runbook. Counts only.

Clear the test only after that run is finished, or when the operator asks to
abandon it. Read `bezalel bookkeeping leases <run_id> --limit 100`
first. A live lease held by another run is not yours to clear: stop and
report it.

Clear-out removes the **test** container and its volume, the volume name
being the container name plus `-data`, as data-platform setup allows. Then
create the missing databases again and apply store DDL. The next test
installs and enables the source on that empty test instance. Captured files
stay. A production container, its volume and its data stay. Stopping a
container to clear a worktree is not this clear-out.

## Keep the source runbook current

Maintain the following operational record, updating observations in ET:

- Scope: environment, source/feed, target and delivery, destination, current
  authorization, complete inventory/evidence references and source cadence.
- Version references: deployed Rules, dataset/matching/merge configuration,
  reference/shared inputs, runtime and the evidence supporting their use.
- Current work: run IDs, counts, last verified progress, active ownership/leases
  referenced from Bookkeeping, pending deliveries and last successful inventory.
- Resource plan: actual allocation, competing work, measured unit costs,
  chosen concurrency/bundles, estimate range and reason for any adjustment.
- Reconciliation: considered/selected/already-processed files; outcome counts;
  detected renames/drift, pending links, verification and Journal receipts.
- Recovery: blocker, retained pins, deadline, next safe action and its owner.

Prefer an existing source's operational record. If none exists, create one in
the task's private evidence area and retain its path in the workstream handoff.
The record is a readable index; a Markdown checkbox never grants a lease,
approves a rule or marks a Journal event delivered. A resident operations agent,
notification channel or future scheduling hook requires its own implementation
and authorization; this skill only directs the agent while it is invoked.
