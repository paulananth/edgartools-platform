---
name: data-operations
description: "Operate configured sources and stores on the databases each store runs on (data-platform STORES): watch in-flight captures, check delivery readiness, run or recover loads and report timings and catalog status. Data Platform owns store DDL; Data Onboarding owns source-specific Silver table creation; Bookkeeping owns load-job configuration."
---

# Data Operations

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Use the [provider registry](PROVIDERS.md) and retained captures before
proposing a provider lookup. An unverified registry fact is not permission
to make the request.

Data Operations establishes load readiness, operates or recovers supported
loads, and independently reconciles their stored results. It maintains the
source runbook and reports verified outcomes, counts and blockers.

## Shared rules

Follow [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops) for
operator approval, switch-on, provider requests and private credentials, and
[Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops) for
configuration-only work. Readiness, a tested version, a runtime login or prior
local proof authorizes no new run, force, activation or hosted use. Carry the
authorization for the exact environment, target, delivery and action.

## Start with live state

1. **Match the scope.** Take the checked source, declared target or subpipeline,
   readable capture receipts and [configured store duty](../data-platform/CONNECTIONS.md#database-connections-and-duties).
   Stop on a missing prerequisite or authorization; route it to the [owning skill](#decisions-artifacts-and-handoffs).
2. **Check readiness.** `bezalel doctor` must pass for the selected duty.
   `bezalel rules sequence check --source <source>` checks the wiring,
   not live readiness. Confirm active Rules, pinned references, registered tables
   and supported workers. Read current runs; inspect leases only at unit grain.
3. **Choose the path.** For [disposable qualification](../data-onboarding/LOAD.md#prove-the-configured-path), use [`bezalel load`](#load-a-capture).
   Operational loads use the [pipeline and loader image](HOSTED-LOADS.md#where-a-load-runs);
   pick the first or recurring [procedure](#operate-an-onboarded-source) for that environment.
   [Resume from the source log](OPERATIONALIZE.md#resume-from-the-source-log) before repeating work.
4. **Verify and hand off.** Keep the loader's file and bundle accounting.
   For each run use `bezalel bookkeeping status <run-id>` and the
   [grain-specific completion evidence](../bookkeeping/RUN.md#verify-or-continue).
   Independently reconcile applicable MDM and Silver keys and counts, and
   confirm required [Journal delivery](../change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery).
   Record verified outcomes or a named blocker and next owner; catalog publication is separate.

Use [Hosted reset](HOSTED-RESET.md) before any store clear. For authorized promotion,
follow **Configuration promotion** in `docs/runbooks/edgar-intelligence/ci-cd.md`
and read back the active version. For timings, see [retained run evidence](TIMING-REPORTS.md).

## Decisions, artifacts and handoffs

| Decision or evidence | Owner | Handoff |
| --- | --- | --- |
| Delivery completeness | The acquisition or capture producer | Supply the completed capture, expected files and receipts. Data Operations checks the selected delivery and holds the affected load if evidence is missing; it does not acquire more bytes. |
| Source configuration and store readiness inputs | [Data Onboarding](../data-onboarding/SKILL.md) for new source configuration and first-time Silver tables; [Refining Rules](../refining-rules/SKILL.md) for changes; [Data Platform](../data-platform/SKILL.md) for store schemas and shared DDL | Hand over checked configuration, the declared target and registered tables. Data Operations reads back readiness in the selected environment and routes any mismatch to its owner. |
| Load-job definitions, frozen work and control evidence | [Bookkeeping](../bookkeeping/SKILL.md) | Hand over the declared job, original run, configured grain and control evidence. Data Operations starts or recovers the authorized load through that contract; a control gap goes to Bookkeeping. |
| Stored effects and check meaning | The worker or destination owner verifies its effects; [Data Quality](../data-quality/SKILL.md) owns check definitions | Supply readback and required check evidence. Data Operations independently reconciles the actual stored keys and counts with the bounded scope; it does not change check meaning or admit a unit report. |
| Durable receipts and pending delivery | [Change Journal](../change-journal/SKILL.md) verifies receipts; the producer owns replay and acknowledgment | Carry the exact processing matches or verified receipts. For a pending outbox, hand the committed intent back to its producer, including Bookkeeping for its control outbox; receipt delivery does not finish the load. |
| Operational acceptance and completion | Data Operations | Combine environment readiness, configuration, capture receipts, same-run evidence and independent destination readback. Record the verdict, unresolved checks, timings and next owning action in the source runbook. A local proof does not qualify a hosted run. |
| Catalog evidence | [Data Catalog](../data-catalog/SKILL.md) owns business meaning; [OpenMetadata](../openmetadata/SKILL.md) owns publication and native readback | Pass the verified load evidence and exact run state to the catalog workflow after the load. A catalog entry never starts, resumes or proves a load. |

The [shared ownership index](../data-platform/OWNERSHIP.md#the-contract) holds
both sides of these handoffs.

## Load terminology

A **load** covers its source **pipelines**. A **subpipeline** is one source and target that a lane can take, listed under
`subpipelines` in `rules/load-jobs.yaml`. A subpipeline runs one or more **steps** declared in `source.yaml`, such as `source.read`.
Use `load_jobs.py --closure --subpipelines <name>,...` to build the named load input. The Step Functions input field is `steps`.
`--closure` reads the load jobs file alone, so it needs no capture storage; `--list` lists the capture storage for each delivery's folders
(a folder or `s3://` prefix), so it needs that storage readable.

**One source and target runs one subpipeline at a time, unless the file says `concurrent: true`.** The scheduler (`ready` in `load_jobs.py`)
takes no subpipeline whose source and target a running load already holds, since two loads of one pair write the same outputs. A pipeline
split into subpipelines of one source and target is taken in turn by the lanes: the split makes each one shorter and restartable, never
faster. Two subpipelines of one pair run together only when each states `concurrent: true` and their capture runs (one for each delivery of
their inputs) share none; a load running outside the scheduler always holds its pair, while a load of a subpipeline the scheduler runs is its own and holds nothing from its siblings; it is told apart by the `--capture-run` on its command line, for its processes, memory, errors
and status. Write `concurrent: true` only after a proof on a disposable store that two of them loading at once leave the same rows as
loading in turn. Disjoint capture runs do not prove it: an upsert by key commutes only when no key is written by both, a derived
table rebuilt for the companies a run's files changed may not, and a snapshot never does.

## Find the root cause, silently

A step that fails, a reading that disagrees with another, a retry about to be the fix, or a surprising time: find the root
cause by the [five whys](../data-platform/ROOT-CAUSE.md) before acting or reporting, silently, and report the conclusion.

## Publish a subpipeline's quality results and status to the catalog

The catalog describes the load; it takes no part in one (the [openmetadata skill's pipeline execution boundary](../openmetadata/SKILL.md#pipeline-execution-boundary)).
A load neither reads nor writes it. After a load, `load_jobs.py --catalog-status` publishes each done subpipeline's latest Bookkeeping run twice: its
verified quality results (`rules catalog publish --bookkeeping-run`, the flag that carries a load's quality receipts; `--results` is a direct
silver run's file, ignored beside it), then the target Pipeline's status (`rules catalog status --bookkeeping-run`).
Use the [configured catalog connection](../data-platform/CONNECTIONS.md#snowflake-and-catalog-services).
After an AWS load, `infra/load-pipeline/aws-catalog.sh <run>` reads its
CloudWatch log. Status may publish without quality results; mark absent verification as missing.

After a reset the catalog still says "Successful" for each subpipeline from before: history, which each subpipeline's new run supersedes. Read a status
with its run's time, never delete the old ones without the operator's word, and bring the catalog's text up to the rules once the stores
are initialized, on its own (the init runbook's catalog step, `docs/runbooks/edgar-intelligence/init.md`, owns the commands).

## Report a running load from its evidence

Never report a load as "running". Run `load_jobs.py --status --run <label>` with the exact `RUN` passed to `infra/load-pipeline/load.sh`; the output names it.
Omitting `--run` may inspect a different run's state. `--json` feeds [load-monitoring](../load-monitoring/SKILL.md). For each subpipeline, report:
how long against its bound, how far (bundles done and the minutes left at the rate so far), what it wrote (rows a minute
in its store, and which other running subpipelines share that store), its processes' CPU and memory, the age of its log, and its
verdict. The database sessions are shown by store (working, or waiting on the client), read as the reader login.

Read the verdict, not the word "running":
- **progressing**: its processes worked, its log moved in the last ten minutes, or one of its own database sessions (tagged `chain-<subpipeline>`) is active or
  changed state lately; a neighbour's writes never count. There is no "unclear": a subpipeline that is not progressing is stalled, with five whys;
- a subpipeline that **stopped**: read its own errors file (`chain-<RUN>-<subpipeline>.log.attempt-<n>.errors`), not the shared error log;
  report the cause; call it `abandoned` only if Bookkeeping records that state.
- **no sign of work** (stalled, with its five whys printed): no CPU, no session of its own working and a silent log: read its log and the stores folder's `load-errors.log` (and `.1`, rotated at 10 MiB)
  before saying anything else, since it may be stalled;
- **waiting on database locks** (three or more sessions): the contention ladder of the daily-run runbook;
- a store note, **client-bound, not the database** (more than half its sessions waiting on the client): the machine
  running the loads is the limit, so more workers on it will not help; run the loaders on more compute;
- **cannot finish in its remaining attempts**: raise its workers or its minutes now, not at its last attempt.

A subpipeline's workers are found by their parentage (a spawned worker's command line names no source) and the count shown is the one
the load was started with; a subpipeline that reads 0% CPU with several workers is a status that missed them, not an idle subpipeline.
A single-document subpipeline has no progress in its log: say so, and report its database rows and sessions. A store's rows are
shared by every subpipeline that writes it and cannot be split: say which subpipelines share it. Check a running load every 30 minutes
and report what changed, with the evidence, not that it is still going ([on AWS](../load-monitoring/SKILL.md#watching-an-aws-load-from-the-agent)).

## One login for every load

The [loader duty](../data-platform/CONNECTIONS.md#database-connections-and-duties),
`edgar_loader` in `worker.env`, changes rows, not schemas. Missing tables
block loads; account retirement is separate access work.

## Diagnose with the reader login

Use [Database Monitoring](../database-monitoring/SKILL.md) for sessions, locks,
waits and sanitized logs. The [reader duty](../data-platform/CONNECTIONS.md#database-connections-and-duties)
also supports source-scoped shapes and counts when a failure needs retained
record evidence; follow [Before a load starts](HOSTED-LOADS.md#before-a-load-starts).
Use bounded aggregate output, never record values, and do not diagnose as the
owner, administrator or loader.

The scheduler judges the machine by what is happening now: the load average against the cores, and memory free. Swap used presses
only while memory is short, because the system keeps swap long after the load that filled it; reading swap alone holds every
start back on a machine with memory to spare.

## Source creation belongs to onboarding

A load creates no table. Route a source's missing or mismatched first
Silver table to [Data Onboarding's target procedure](../data-onboarding/TARGETS.md);
route a missing store schema to Data Platform. An approved reset can invoke
Data Platform's reinitialization procedure without transferring ownership.

## Accept an onboarded source

Follow [Operationalize a source](OPERATIONALIZE.md#accept-an-onboarded-source)
for the onboarding evidence and operational acceptance criteria.

## Operationalize every domain

Follow [Operationalize every domain](OPERATIONALIZE.md#operationalize-every-domain)
for MDM, RDM and Silver readiness and restoring published code sets.

## Qualify Silver storage

Read [STORES.md](../data-platform/STORES.md), "Qualify Silver storage", before declaring a Silver store ready on an engine.

## Operate an onboarded source

Use [INSTALL-SOURCE.md](INSTALL-SOURCE.md) to check and operate an already
configured source. For hosted loads, read [HOSTED-LOAD-ONETIME.md](HOSTED-LOAD-ONETIME.md)
for the first load and [HOSTED-LOAD-DAILY.md](HOSTED-LOAD-DAILY.md) for later
deliveries, then [HOSTED-LOADS.md](HOSTED-LOADS.md).

For an approved provider capture already underway, follow [Watch an in-flight capture](HOSTED-LOAD-DAILY.md#watch-an-in-flight-capture).

## Load a capture

One command loads a captured delivery through one source's target, from start to finish. It knows no source, target or store by name. Everything comes from the rules files and the stores folder you give it. `--capture` is a folder or `s3://bucket/prefix`, read where it is: never copy a capture to load it. A load sends its quality results to the catalog whenever the catalog settings are in its environment, so a test load into a disposable store never sources them ([Load](../data-onboarding/LOAD.md)).

```bash
bezalel load \
  --source <source> --target <target> \
  --capture <capture folder> --capture-run <capture run id> \
  --stores <stores folder> \
  --workers <readers> --bundles <runs at once> --minutes <window>
```

Operational loads use the declared `grain: run`; see [By the unit](UNIT-GRAIN.md)
for unit-grain runs. Start operational loads through the [loader image](HOSTED-LOADS.md#where-a-load-runs)
with `infra/load-pipeline/load.sh <subpipeline>...`, not from a checkout.
For disposable qualification, [prove the configured path](../data-onboarding/LOAD.md#prove-the-configured-path).

`load_jobs.py --auto` takes ready subpipelines by priority, then longest chain.
By hand: `--begin`, `--lane <number>` for each of `--lane-count` lanes, then `--finish`.
`waits_for` defines dependencies; each lane is one slot. Run labels can repeat.
`--status` reports whether a state file matches the store and its generation or is set aside.
Size `--workers` and `--bundles` by **Fit the load into the window**.

- `--stores` is the stores folder configured through
  [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
- **Prove on the intended engine.** Follow [Testing](../testing/SKILL.md),
  obtain scenario approval before new test code and reuse matching proof.
  For a changed path, rebase and `uv sync --reinstall-package source-contract`
  before disposable proof; never substitute a shared-store load.
- **Create a store from an up-to-date checkout, and keep its lifecycle there.** `up` refuses a checkout
  behind `origin/main`, and a store belongs to the checkout that created it: `up`, `stop`, `backup` and `copy`
  from another checkout stop at "Environment belongs to another worktree". A stale untracked skill link
  blocks fast-forwarding the main checkout; remove the link (not its target) first.
- Add `--fact name=value` and `--file name=path` for each input the target's
  `run` declares; `scripts/run_inputs.py <source>` in the data-onboarding skill lists them.
- **A delivery's date is read from the capture, never typed.** A target whose files carry the date in their names says
  `delivered: {key: <pattern naming year and quarter, month, or month and day>, fact: <run fact>}`: the load fills the
  fact and takes the publication's revision from the date, and prints both. Giving that fact by hand stops the load. Write
  `delivered` on a new target whenever the file name states the date; type a fact only for what no captured file states.
- **A load creates no table.** Data Onboarding creates a new source's approved Silver spec and first-time source table; Data Platform owns store setup and generic DDL. Before the first load, and after any change to a silver spec, register every committed spec of the source and of the tables built from it (`bezalel silver register` for each file in `bezalel silver order` order, as the silver owner): a spec the store refuses is named then. A load also stops before it submits anything, naming every table whose held spec differs. A held table with a refused spec is rebuilt from its capture (dropped and registered again by the silver owner) when it is derived or empty, and otherwise the spec is registered as a new table. Data Operations stops before submission if a table is missing or mismatched. Hand the issue to the owning skill; loads use the runtime login and never read owner logins.
- **Look on the machine before asking to capture.** Reading retained files needs no provider request, so search
  every place below before asking for one. Say which you found: a cohort proves a path, never a delivery's totals.
- **The engine reads no gzip.** A folder of `.gz` files stops as "malformed": unzip a copy, then write its receipts.
- **Receipt only a completed capture.** For a verified `provider.capture` output
  lacking `receipts.jsonl`, use `scripts/capture_receipts.py <capture folder>` once.
  It never replaces a receipt file; a partial or unverified capture stays blocked.
- **A changed publication needs a new revision.** Diagnose a contradictory
  revision from the stored evidence and use the engine's `load --prerequisites` to read the
  proposed revision. Apply an authorized higher `revision:` from `inputs.yaml`,
  or explicit force when the operator has named that scope. A changed input
  or refusal alone does not authorize force.
- **Check when in doubt.** The engine's `load --prerequisites` needs no `--capture-run` and writes nothing.
  It lists finishable, retained and blocked runs with reasons plus documents
  and bundles. It authorizes no replacement run and does not certify readiness.

What it does, in order:

1. **Finishes eligible open work.** Matching `running` or `waiting` runs of
   this source and target continue first; report any that cannot continue.
2. **Picks the documents.** It takes the capture's receipts that match the
   target's first step's `files` pattern, or every receipt when no pattern
   is given.
3. **Cuts bundles.** Each bundle holds at most the source's
   `execution.max_artifacts` documents.
4. **Loads each bundle.** It prepares the bundle (`mdm prepare-capture`),
   then, only when a bundle has something new, checks the tables, the deployed policy and the registration (once for the load, and before a target's
   preparation, which writes; a refusal stops every bundle),
   and submits it (`rules run`), works each step in its declared order and
   finalizes. `--bundles N` loads N bundles at once. Each is its own run,
   because bundles of one target are one wave, not a
   queue, and on PostgreSQL their silver rows merge by key side by side (a snapshot takes the whole table). A bundle that stops does not stop the others. Once `--minutes`
   has passed no new bundle starts, and every stop is named at the end. The Change Journal leaves out documents already loaded under
   these rules. Already-loaded documents are counted and skipped, and an
   unchanged rerun starts no work. "These rules" are the source's own rules and the part of the merge policy that
   acts on it (its rules, their identifier contracts, the kind's field defaults), so a rule of another source does
   not load its documents again. If a bundle says `512 of 512 documents to load` when you expected `already loaded`,
   something in that slice changed: find what before the load spends hours.
   **Force publish** (`load --force`) is the explicit exception: it ignores the Change Journal and processes every
   document of the source again, as a new publication of the capture run (`<run>+force-<time>`); the journal records
   it as forced. Use it only for the operator-authorized rebuild scope, never for a daily run.
   Through the pipeline: `infra/load-pipeline/load.sh --force`
   (every load job, or the named ones); its fresh `RUN` label keeps the forced load's state apart from the earlier one.

It prints one line per bundle as it goes. At the end it prints a JSON
summary: documents loaded, documents already loaded, and each run's id and
counts.

**Continue matching open work first.** Use the configured grain and original
pins when the retained run is finishable. Report a blocked or abandoned run
as such, and keep inaccessible evidence and the original run visible.
The Journal skips exact processed-file matches; an unfinished run may still
re-enter a worker. Do not report that execution was skipped without evidence.

### A load needs no file made for it

A source's records all go to the Merge Stage, and the matching rules decide there what each joins. A load is
never given a list of which records to take: a record that finds no golden record waits in the Stage, or is
created, as its entity type's rule says. A target's `run` names only facts the caller must bring (a capture run,
a time, a count the provider states).

Declared `preparation` operations finish before new bundles, under the selected worker login. Reuse a hash-bound
cached projection only for identical bytes, population, recipe, policy and runtime; an unchanged repeat applies
nothing. EOF and count verify the declared complete scope; independent provider completeness needs publisher
evidence.

### An entity type is complete when all its sources are mastered

A golden record of an entity type comes from every source whose records name one, not from a single source. So
one source's load is that source's part of the entity, never the entity.

- **Report a load as a contribution.** Say which source loaded, how many of its records were mastered and how many
  its classification set aside (counted apart, never as mastered), and which sources of that entity type are still
  missing. "The entity is loaded" is true only when every source of the kind has loaded.
- **The entity is done when** each source of its kind has loaded, the links between them have run (identifier
  joins as records arrive; name pairing through its pass where the rules declare one), and the explained count
  finds no record unexplained, counted for every source at once.
- **Do not size the entity by its first source.** The count after one source is what that source's classification
  passes, not the entity.

### Examples: an entity from several sources

The Company entity is mastered from the SEC company filers, the N-PORT registrants, Form ADV advisers and
custodians and GLEIF. After the SEC company source alone, the count is the listed operating filers it passes (the
rest are set aside by its classification), not the Companies; GLEIF joins the Company that holds its LEI or creates one for an active general entity, and
the SEC Companies pair with GLEIF through the waterfall pass, which runs first so a paired record joins its filer. A Security is mastered from OpenFIGI, N-PORT
securities and 13F securities in the same way.

### Where retained files are

The captures folder (`CAPTURES`) holds every delivery a load reads: `~/.local/share/edgartools/mdm/captures/` on this machine,
`s3://<bronze>/load/captures/` for an AWS load. A load reads it where it is. `sources/<source>/inputs.yaml` lists each delivery with its folder there,
and a subpipeline of `rules/load-jobs.yaml` loads them all in order, or names the ones it takes with `input:` (a name or a list). A subpipeline's name holds no date: a new file is a line there. A source captured every day names its folders by a pattern instead (`folders: <parent>/daily-*`): each complete folder (one holding `receipts.jsonl`) is a delivery named after it, in name order, with the facts and revision its `delivery.json` states; a complete folder without one stops the load. `newest: true` takes the last folder alone, for a source whose every folder holds all its records, so a load never reads superseded copies again. The load's AWS task lists the captures prefix, so its role holds `s3:ListBucket` on that prefix as well as `s3:GetObject`. A capture checks what the load will refuse (its size limit, an answer it cannot wholly read) before it writes receipts. Each such folder states a revision above every earlier delivery of its source: the merge refuses two publications of one source at one revision whose records differ ("contradictory publications"), and ranks a longer revision above a shorter one, so a capture's revision is its time on the scale a forced load's is on (`capture_folders.revision`), or every folder captured after a forced load loses to it. A capture command approves its own URLs rather than adding a prefix to `sources/<source>/source.yaml`, since that file is part of the source's processing identity and a change to it processes every captured file again. Read that file, never a list copied here; `load_jobs.py --list` shows each subpipeline's resolved folder.

**A load never proves.** It reads its deliveries from `captures/` only, at every stage (extract, transformation, merge,
silver): no second root, no proving run before or inside it. Check a rule change on a disposable store ([cheapest proof](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)).

### When it stops

Run the same command again after fixing the cause: it finishes the open run first.

| You see | It means | Do this |
| --- | --- | --- |
| `N of M did not finish: <bundle>: <error>` | A bundle stopped, or `--minutes` passed before it started. The others went on. | Read the named error (the database's own line, `(psycopg2.errors.X)`, not the driver's last line), fix it, run again. |
| `Run <id> ended <state>, not complete; its checks: ...` | A run check did not pass. | Read `bookkeeping status <id>` (`run.checks`). Never submit the bundle again. |
| `Run <id> of <source> <target> is blocked` | Bookkeeping stopped that run under the active rules version, on corrupt or missing evidence. | Recover it ([recovery](../bookkeeping/RECOVERY.md)), then run again. |
| `declares no <target> target` | No target of that name in the source file. | Use a target listed there. |
| `lands silver table(s) ... with no silver-*.yaml spec` | The target lands a table no spec describes. | Add the approved spec ([data-onboarding](../data-onboarding/TARGETS.md)). |
| `all N documents already loaded` | The Change Journal holds every document of that bundle under these rules. | Nothing to do. |

Two kinds of run are reported and left as they are, and their documents load again in a new run (the Change
Journal never recorded them): a blocked run under a retired rules version, and an open run pinned to other
worker code. A unit that failed, a lease or a pinned worker is [By the unit](UNIT-GRAIN.md).

### Restart a running load for new code

A restart starts a new run when the worker code changed, so it reads and prepares again and its merge
passes over every batch it already merged. Price both before stopping a load (measure the read and prepare
time and the seconds a merged batch costs); restart only when the gain beats that cost, and let a nearly
finished run finish.

### A source loaded under rules that no longer fit it

Load it again: no command clears a source, and no row is deleted by hand. A changed rule or dataset code is a new processing
identity, so the Change Journal passes the documents again and the Merge Stage merges each file again under the new policy. A
golden record made under the old rules stays; removing one is a hosted reset ([HOSTED-RESET](HOSTED-RESET.md)). Reload the rules
under a new version label and activate them (merge policy first), then `load` with a **new** `--capture-run`. Runs left open before
are finished or left as they are (see "When it stops"). Read the load's own report (`Done: N documents loaded`, and the runs it
finished or left) before the next source.

### Fit the load into the window

The operator names the window. A plan that does not fit it is not the plan.
Work it out from counts before starting:

1. **Documents and bundles.** Count the documents not yet loaded, and divide
   by `execution.max_artifacts`.
2. **Wide and narrow steps.** A wide step has one unit per file or group
   (`source.read`). A narrow step is one unit per bundle (`mastering.merge`,
   `mdm.prepare`). Only more bundles at once shorten narrow steps in total.
3. **Bundles and readers.** The workers a subpipeline can carry come from the compute it runs on, its capacity profile (`load_jobs.py --capacity <local | aws-small | aws-medium | aws-large>`, the profiles in `rules/load-jobs.yaml`): a worker is sized at half a gigabyte and four share a vCPU, so a 1 vCPU, 4 GB task carries up to 4 and a 2 vCPU, 8 GB task up to 8, and a bigger task a new profile with no code change. A subpipeline starts at the load jobs file's workers held to the profile's range, and a running load's workers change only by the limits stated for it, up first and down only for a stated reason ([HOSTED-LOADS](HOSTED-LOADS.md#adjusting-a-running-load)); `local` is this machine measured at half its memory. `--workers` sets the worker budget for each subpipeline. Its steps use that budget at either grain, sharing it across the units of a step with fewer units than workers (Resource sizing (Edgar Intelligence runbook)); keep `--bundles` × `--workers` near the core count. `load` never starts more workers than a step has units left. A merge into shared masters stays at one bundle when memory is the limiter.
4. **The bound.** Measure one bundle first (`load` prints each run's
   minutes). The load takes roughly (the number of bundles ÷ `--bundles`,
   rounded up) × that time.
   Expect each bundle to run slower when the cores are shared. A target that
   reads another target's runs waits for that target. If the total does not
   fit the window, say so and do not start. Never drop files to make it fit.
   Time the first bundle of every source this way.
   Keep the machine for the load: a load sharing its Docker with a large test run stops bundles (a deadlock, a closed
   connection, a failed read) and finishes late; a stopped
   bundle is resumed by running the same command again.
5. **Memory and shared masters, not only cores.** Bundles of one target
   that merge into the same masters collide: with several bundles at once
   on a small machine, most merges stop "Prepared state changed; re-assess"
   and others are killed for memory (status -9). Even one at a time, a merge
   can be killed for memory. Run such merges one bundle at
   a time, and measure one merge's peak memory against the free memory
   before choosing `--bundles`.

   **Rule:** a merge that saved every batch can still die writing the receipt if that step reads every payload at once; count applied batches before blaming the saves, and measure a merge that has never run (a rerun that only writes the receipt measures nothing about saving).

### Estimate first

Before a load of many deliveries, a long capture or a backfill, estimate it with
[performance-tuning](../performance-tuning/SKILL.md#estimate-before-starting) and say the estimate.

### While a load runs

- **A long run shows its progress.** Sample any run over ten minutes in its first two minutes with
  `scripts/dev/run_sample.py`. Send its output to a file, unpiped: a `| tail` hides a slow page until the run ends. A
  build with no progress line gets one before it starts.
- **Keep the machine awake and on power.** Sleep stops the workers; the same
  command resumes the load, with nothing loaded twice.
  On macOS, check `pmset -g` (`sleep`): while the machine sleeps, Docker,
  every test container and the shared server freeze, and brief Power Nap
  wakes make a run look slow, not stopped. Start a long run or test as `caffeinate -i <command>`.
- **Measure a slow load with `scripts/profile_load.py`, never by hand**.
  `progress` shows, for the running runs, the units in each state per step and how long they have run: the
  answer to "how far is it", and it lists runs left `running` by a load that was stopped.
  `failures` groups the units that hold an error by step, state and error shape, with counts: read it before
  opening the load log.
  `steps` gives each step's share of a finished run;
  `sample` ranks what the database ran, once a second. Configure profiling connections through
  [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
  For a statement inside a function, set `shared_preload_libraries=auto_explain` with
  `auto_explain.log_nested_statements=on` and read the server log. The first answer is the step; the second,
  the statement.

### One design for every target

A target that differs from the others with no reason in its data is a defect. Before a new or changed target
merges, expand every source's targets into one table, setting by setting (grain, run facts, files read, steps,
lease settings, workers), and explain each difference by the data. A setting no code reads at that target's
grain is deleted. A captured file is read once however many targets read it: a load takes the extract another
target of the stores wrote from the same content with the same rules and worker code (kept by content under the
manifest root's `extracts` folder; a run makes its own when a taken one is removed), so give two targets that need the same extract the same rules file and context.
A second target stays only where it is a second publication or lands another table. Do not write a source-specific driver script: a missing step is a gap in
`load`, fixed there. `--workers` sets the subpipeline worker budget used to run each of its steps. A source's
`execution.workers` is threads inside one read unit, worth setting to 2 only where a unit reads many files.

## Operate the recurring loop

1. **Inventory and readiness.** Account for the entire declared delivery and its
   acquisition completion evidence, expected/available file counts and receipt
   hashes. Check approved processing versions and required references. An existing
   folder or timestamp alone cannot establish downloaded-and-ready status. Let
   independent ready sources proceed when another source is delayed; hold only
   genuinely dependent work. Never start acquisition to resolve a missing delivery.
2. **Changes.** Compare with the last verified inventory and consult the Change
   Journal under the actual processing identity. Distinguish new bytes, changed
   rules/shared inputs, suspected renames and schema drift using the Edgar Intelligence daily-run runbook. Route
   new feeds to [data-onboarding](../data-onboarding/SKILL.md), shape/meaning changes
   to [data-profiling](../data-profiling/SKILL.md), and existing rule changes to
   [refining-rules](../refining-rules/SKILL.md). Routine deliveries reuse applicable
   qualification and approval; missing version evidence is reconciled, not invented.
3. **Size the work.** Measure usable CPU, memory, disk, database connection budget
   and competing work at the actual execution host/container. Fit the load into
   the window (**Load a capture**) before choosing `--bundles`. Use prior verified measurements and current supported bounds to choose
   concurrency and bundle size.
   Unknown estimates start conservatively; exhausted
   resources wait. Size divides the whole backlog into work, never drops records.
   A proof is not this step: [Choose the cheapest proof](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)
   stops once every new case is shown. A load still takes every file.
4. **Submit or resume.** Run `bezalel load` (**Load a capture**): it
   resumes an open run before submitting. Underneath, use [Bookkeeping run](../bookkeeping/RUN.md) and
   [recovery](../bookkeeping/RECOVERY.md) for the existing task protocol. Keep the
   source-owned steps, original input/rule/reference/runtime pins and authoritative
   leases. Run declared local prerequisites only through supported approved paths.
   A preferred `after` order does not pull another source into this run. When
   the task is one source at a time, use [Operate an onboarded source](#operate-an-onboarded-source)
   and finish that run before the next source. Missing common-command support
   remains a blocker, not permission to invent source-specific orchestration.
5. **Work.** Each worker checks its own units. Adjust dispatch
   between invocations within supported limits as capacity changes. Changing a
   frozen contract or input requires new work; preserve the existing run. Inspect
   progress, contention, failures and pending events with bounded queries. Use
   [Change Journal](../change-journal/SKILL.md) for receipts/delivery recovery through
   the producer that owns the outbox, never direct edits to journal or run state.
6. **Close or hand off.** Apply [completion evidence by grain](../bookkeeping/RUN.md#verify-or-continue).
   Account for selected, skipped, processed and refused work. Reconcile exact
   MDM and Silver outcomes where applicable against separate stored readback;
   verify required checks and Journal acknowledgment. For a recorded target,
   unchanged replay selects zero new files and starts no run. Report missing
   evidence and blockers with the run ID and next owner.

For a monitoring request, check every 30 minutes and exit on completion,
blockage, cancellation or the deadline. A quiet interval sends no message.
At expiry retain resumable state and report the next action.

### Schedule a recurring load

A schedule repeats steps 1 to 6 above; it adds no step of its own.

- **What may be scheduled.** A `load` of files that are already captured. A
  scheduled run never starts acquisition and never makes a provider request. A
  schedule that would fetch is a different job: it needs the operator's
  permission for that request, recorded in the schedule itself with the words
  and the time.
- **Where it runs.** On the machine that holds the store, because the load
  needs the store's connection files. The agent runtime's scheduler can run a
  session-bound interval there; a hosted routine reaches only a hosted store.
  A hosted load writes MDM, RDM and Silver to Snowflake-hosted Postgres; Snowflake
  reads them only through the managed mirror. `--stores` selects connections, not an
  environment by itself: verify they target the requested hosted stores before
  planning or loading. See [AWS and Snowflake
  operations](../aws-snowflake-operations/SKILL.md#data-layers).
- **What one scheduled run does.** Read `profile_load.py progress` first.
  The configured loader finishes matching open runs before submitting new work.
  Report runs that cannot continue with their blocker; never repin them.
  Report `progress`, `failures` and `quality` as counts and times, no values.
- **How it ends.** Every schedule carries a deadline and an exit for each
  outcome: complete, blocked, cancelled, deadline. A quiet interval sends no
  message; a failure or a finished bundle does. At the deadline it keeps the run
  resumable and reports the next action.
- **Who owns it.** The schedule names the source, the capture folder, the store,
  the interval and the deadline in its own prompt, so the next agent can read,
  change or stop it without asking.

## Durable owners

The [ownership decisions](#decisions-artifacts-and-handoffs) identify the
authorities for Rules, run state, receipts and destination effects. The
source runbook holds references, measurements and next actions, not authority
to mark work complete.

Use the existing shared stores and private role connections. Preserve captured
data, source identities and exact integer precision. Public reports contain counts
and invented examples; keep credentials and row-level evidence private.

## Handshake

Give [load-monitoring](../load-monitoring/SKILL.md) the load jobs' status, run
label and worker limit. Act on its and [database-monitoring's](../database-monitoring/SKILL.md)
evidence through the supported runtime and Bookkeeping recovery path
([adjusting a running load](HOSTED-LOADS.md#adjusting-a-running-load)).
Send an unexplained failure to [Production Support](../production-support/SKILL.md)
with the run label and bounded logs.
