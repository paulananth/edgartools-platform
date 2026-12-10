---
name: bookkeeping
description: Initialize Bookkeeping, or plan, validate, run, inspect and recover work through loader-independent control and its worker task protocol. Enforce separation of worklists, leases, checkpoints and verified evidence from external workload execution and destination verification. Source interpretation belongs outside Bookkeeping.
---

# Bookkeeping

> Part of the **data-platform** skill, installed as one package with its
> commands. Start there for setup (install, stores, `edgar-warehouse doctor`)
> and for the whole flow; this skill holds one step's detail.

**Modes:** init, plan, validate, run, status, recover. Bookkeeping
owns work control and verified completion. Workers, each in its own process,
own the work itself. `edgar-warehouse rules run` submits the approved versions;
workers then pull the work (`edgar-warehouse workers work`), each checking
its own result once, and `edgar-warehouse bookkeeping finalize`
delivers control's events and records the run's checks. There is no
`bookkeeping run` command. Plan,
validate and recover are steps you follow with the existing commands; they are
not commands of their own.

## Required independence

Bookkeeping must operate without any loader or domain implementation installed.
Its control process, CLI construction and helpers must not import, instantiate
or call loaders, parsers, Silver/MDM implementations or source-specific
execute/reconcile/verify callbacks. Passing the whole Bookkeeping object to an
external operation also violates this requirement. Moving a callback to another
file or selecting its name in YAML does not remove the dependency.

Use a fixed task protocol with immutable specifications and references. External
workers execute and reconcile effects and check their own results.
Bookkeeping owns dependencies, leases/fencing, retries, checkpoints, evidence
admission and control outbox delivery. Source/feed names are opaque selection
metadata; source grammar and domain checks stay outside control.

Read [INDEPENDENCE.md](INDEPENDENCE.md) before planning or changing an execution
path, validating its architecture, or running/recovering it under this contract.
It defines the evidence required to claim independence and what is built so
far. Never add a callback.

## Shared rules

Follow [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops) for
provider requests, secrets and the operator's approval of a Rules switch-on,
and [Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops) for
configuration-only onboarding. Keep credentials in the configured duty
environment. A plan, a passing proof, a declared feed and a worker login
grant no execution, provider or activation authority. Stop at the missing
prerequisite; do not bypass it through another profile, an edited manifest
or a direct destination write.

## Decisions, artifacts and handoffs

Bookkeeping owns the execution plan and the evidence that its required work
completed. It does not interpret source data or perform destination checks.

| Decision or artifact | Owner | Handoff |
|---|---|---|
| Reader, Dataset Contract and source target intent | [Data Onboarding](../data-onboarding/SKILL.md) for new work; [Refining Rules](../refining-rules/SKILL.md) for live-rule changes | Send the declared source, target and inputs to Bookkeeping. The configured reader interprets the bytes; the execution plan does not remap them. |
| Domain check definitions and dispositions | [Data Quality](../data-quality/SKILL.md) | Source configuration applies approved checks; workers evaluate them and produce evidence. Bookkeeping checks the report's binding and coverage, not the business meaning of each check. |
| Execution configuration and run control | Bookkeeping | Accept the declared target/grain, approved frozen Rules reference and bounded input manifest. Supply the `bookkeeping` execution section, load-job definitions and worklist requirements; the Rules runner freezes the submission. Return run status, pending work, checkpoints and admitted reports to Data Operations. |
| Effects, reconciliation and destination proof | The declared worker profile | Take an immutable task reference. Return the output and readback/check evidence. For `grain: unit`, Bookkeeping checks live authority and admits the report before releasing dependent work; it does not call the destination to verify it. |
| Verified-work delivery intent | Bookkeeping, for its own control outbox | Send the immutable control event to the Journal. Workload events and their outboxes stay with their producer. |
| Durable events, processed-file evidence and delivery receipts | [Change Journal](../change-journal/SKILL.md) | Return the matching receipt to the producer. A Journal receipt is not a substitute for a worker's destination check. |
| Start, monitor and recover a configured load | [Data Operations](../data-operations/SKILL.md) | Use the frozen run ID, grain, control status, worker readback and Journal receipts to continue the same work. Route a control-contract gap to Bookkeeping and delivery-only recovery to Change Journal. [Production Support](../production-support/SKILL.md) diagnoses from this evidence; it does not operate the run. |

See the [ownership index](../data-platform/OWNERSHIP.md) for both sides of each handoff.

Use the shared engine in `edgar_warehouse/bookkeeping/clean/`. It retains
control references and evidence; source records stay in their owning stores.
The currently implemented protocol and supported boundaries are in
[the specification](SPEC.md).
The design is linked from INDEPENDENCE.md; its status there says which gates
have run. Existing CLI syntax is not proof of loader independence.
`edgar-warehouse` is the installed data skill bundle (see the **data-platform** skill, Setup). In a checkout of the repository, put `uv run --extra mdm --extra s3` in front of it instead.
Run `edgar-warehouse doctor` first; it checks that every command here exists.

## Start here: plan, verify or continue a declared target

1. **Resolve the work.** Read the source's [registered target and step graph](#source-registration-and-pipeline-discovery).
   Record the source, target, declared grain, environment and input bounds.
   Use `edgar-warehouse rules check --source <source>` to check the declaration,
   and `edgar-warehouse workers describe <profile>` for every step's profile.
   A missing or inventory-only target goes back to Data Onboarding (Refining
   Rules for a live-rule change). An unsupported profile or a worker runtime
   that cannot match the frozen run goes to the worker owner; stop execution.
2. **Bind the inputs.** For new work, tie the Rules digest and processing
   versions to the required run facts and retained capture receipts/files,
   or to the bounded worklist manifest URI and SHA-256. For continuation, use
   `edgar-warehouse bookkeeping status <run-id> --limit 100` and match the
   retained run's frozen Rules, manifest, scope and grain. Stop if those facts
   are missing or disagree; do not substitute inputs or reopen a closed run.
   A captured-file load has no `--feed`. For acquisition only, use
   `edgar-warehouse plan resolve-feed --source <source> --feed <feed>` to
   resolve the binding; stop before capture without permission for each request.
3. **Choose the permitted action.** [Plan](#plan-mode) produces the bounded
   execution bundle; a plan alone proves no effects. [Validate](#validate-mode)
   on a disposable store for changed execution behavior, or reuse matching
   verified evidence. Stop before submitting or resuming if validation,
   destination readiness or authority for the exact environment, target and
   bounds is missing. Neither planning nor validation switches Rules on.
4. **Use the configured grain.**
   - **Run:** use Data Operations' [configured load path](../data-operations/SKILL.md#load-a-capture).
     The job calls `edgar-warehouse load --source <source> --target <target> --capture <capture> --capture-run <capture-run-id> --stores <stores>`
     with any declared run inputs. Use the configured pipeline for operational
     loads. The loader continues the same frozen run from its first step;
     there are no unit claims or leases.
   - **Unit:** for authorized work, follow [RUN.md](RUN.md):
     `edgar-warehouse rules run --source <source> --target <target> --input-manifest <uri> --input-sha256 <hash>`
     returns a run ID; add `--feed <feed>` only for approved acquisition.
     Work each profile in step order with `edgar-warehouse workers work <profile> <run-id> --reports <uri>`,
     then `edgar-warehouse bookkeeping finalize <run-id>`. For interrupted work,
     follow [Recovery decisions](RECOVERY.md) before `edgar-warehouse bookkeeping resume <run-id>`.
5. **Verify and hand off.** Read bounded status. At run grain require a
   completed run plus worker readback and required destination/Journal receipts;
   at unit grain also require admitted reports and checks (`edgar-warehouse bookkeeping checks <run-id>`)
   and no pending control delivery. A successful status command is not completion.
   Record the plan, frozen run ID, grain, verified outcomes and any pending work.
   Hand the run evidence and next authorized action to Data Operations; for
   committed receipt delivery only, hand off to Change Journal. For store
   initialization rather than a target, use [Init mode](#init-mode).


## Invocation and required inputs

```text
$bookkeeping plan --source <source> [--feed <feed>]
$bookkeeping validate --source <source> [--feed <feed>]
$bookkeeping run --source <source> [--feed <feed>]
$bookkeeping status <run-id>
$bookkeeping recover <run-id>
$bookkeeping init
```

These are **skill arguments**, not warehouse CLI commands. Plan, validate and
run name the source; they name a feed only for live acquisition (a run over
files already captured names none). Init operates on the whole
fresh control store, so it does not take source or feed. Preserve values already
provided in the conversation; ask for missing source or feed only when a
feed-scoped mode needs them. Additional inputs are a target/stage range,
environment, bounded input references and,
for continuation, a run id. Infer those when the request or retained evidence
settles them; ask only when the choice changes the intended work.

Resolve `source` to an existing Rules document, accepting a provider name only
when the repository identifies its source document unambiguously. Resolve
`feed` only from an active `acquisition.feeds` declaration, and only for live
acquisition with permission for the exact provider requests. A run over
retained files names no feed. In either case, use the applicable validation
and existing authorization for the environment, target and bounds. Read
documents through `edgar_warehouse.rules.files`.

### Source registration and pipeline discovery

For a source inventory or source-to-domain trace, account for every folder in
`sources/`: each needs its matching `source.yaml`, a `bookkeeping`
declaration with the intended target and step graph, and an entry in
`rules/source-sequence.yaml`. Treat a missing declaration or sequence entry as
an onboarding gap, not an implicit default. A sequence entry with
`target: null` is inventory-only and has no registered source target; do not
report it as runnable through Bookkeeping. The sequence's `after` value is
preferred ordering, not a step dependency or a request to run that source.

A target is written in one shape, and the steps follow from it
(`edgar_warehouse/rules/shape.py`):

```yaml
<target>:
  extract: record.yaml           # the source's last rules file; several when silver lands from another
  master: {keys: {table: <table>, record_column: record, dataset: <dataset>}}
  silver:
    - {name: land_facts, land: {table: <table>, silver: <silver table>}}
```

Each rules file says what it reads in its own `pass` block, so the passes
follow from the files:

```yaml
pass:
  files: "*.zip"                 # a read: which captured files, its units and context
  units: {each: file}
  lookups: {filed: {from: dates.yaml, table: filed, column: id, value_column: filed}}
---
pass: {readings: {rows: {all: rows.yaml}}}     # a join: the rules files it joins
---
pass: {pieces: {step: join.yaml}}              # the record: the join it reads over
```

A pass is named after its file (`row-counts.yaml` is `row_counts`) unless the
block names it; the source's own `source.yaml` always names its pass. A pass
waits for the files it names, so no target writes a wait, a key, a lease, a
check or the record step. The engine reads a rules file without its `pass`
block. Mastering reads the last pass whole unless `master.readings` says
otherwise. `capture: copy` or `capture: provider` is a target that only brings
files in; `record: false` writes no Change Journal record, so the target loads every file again on every run
(a second pass over files another target reads records its own: a file's identity holds its target).
Writing a target another way that gives the same steps loads no file again;
renaming a pass or changing what it reads loads the source once more.
Before a change to a target merges, run each source's end-to-end tests on
local PostgreSQL (`scripts/dev/adapter_test.sh`), one result per source.

To trace a source into a domain, read its `dataset_contracts` and follow
their declared kinds to the merge rules. Then follow the source's
`bookkeeping.targets` steps, inputs, operations and prerequisites to their
outputs. Trace any RDM code sets and Silver table specs as separate configured
paths; neither store is an automatic stage in every target. Confirm each
operation's worker profile is implemented before calling the target
executable. A registration or catalog plan proves configuration only; run
completion requires the validated run and admitted verification evidence in
this skill's **Validate**, **Run** and **Result** modes.

For live acquisition only, resolve the feed binding deterministically first:

```bash
edgar-warehouse plan resolve-feed --source <source> --feed <feed>
```

This read-only helper returns the Rules digest, exact dataset/member set and
available targets. It does not validate input membership or authorize a run;
verify those against captured source manifests in the chosen mode.

Keep source, feed, resolved document/datasets and target in the plan and
validation evidence. Bind the selected feed in frozen worklist control keys
and verify input artifacts belong to those datasets/publications. The runtime
uses `--source <resolved-rules-name>` and `--target`, and an explicit `--feed`
only for a live acquisition run.
Recover a run only after its retained manifest proves the same source/feed.

Confirm live commands with `edgar-warehouse bookkeeping --help` and
`edgar-warehouse rules run --help`.

### The task protocol

A step's `operation` names the **worker profile** that pulls it. The profiles are `artifact.copy`, `source.read`, `source.combine`, `mdm.prepare`, `mastering.merge`, `provider.capture`, `journal.record`, `silver.land` (a reading's table into a registered silver table, checked by asking silver for the unit's own keys) and `silver.derive` (a silver table built from other silver tables, checked by reading it back against a receipt of its keys). Workers
reach Bookkeeping only through these commands, which print JSON:

| Command | Who calls it | What it does |
|---|---|---|
| `bookkeeping claim <run> --profile P --limit N` | worker | Claims units and prints task envelopes |
| `bookkeeping renew --envelope -` | worker | Renews the lease while the work runs. A renewal that cannot reach Bookkeeping is tried again at the next heartbeat; one Bookkeeping refuses stops the work at once |
| `bookkeeping report --envelope - --candidate URI --sha256 H --checks URI --checks-sha256 H` | worker | Completes the unit: its output and the worker's own check report, bound to that work, with every check the step names. The first report pins the profile's runtime for the run |
| `bookkeeping fail --envelope - --message M` | worker | Gives the attempt up; the unit waits |
| `bookkeeping finalize <run>` | operator | Delivers control's events and records the run's checks |
| `bookkeeping grant-profile --profile P --worker W` | operator (migration owner) | Lets login W work profile P's steps |

A worker connects as its own login, with the restricted control runtime grants.
A profile no login was granted cannot claim or complete anything. A profile
group records authenticated membership; it carries no SQL object privileges.
Control is also packaged alone: `packages/bookkeeping` (`edgar-bookkeeping`).

`edgar-warehouse workers work <profile> <run> --reports <uri>` runs a worker. The profiles built are the keys of `PROFILES` in
`edgar_warehouse/workers/__init__.py`; `edgar-warehouse workers describe <profile>`
shows one. A step whose profile is not there has no worker yet: report its
execution as unsupported; never route it through an in-process callback.

Each profile has one `check` of what it wrote, run once by the worker before
it reports. A step that writes a destination (`mastering.merge`, `silver.land`,
`silver.derive`, `journal.record`, `provider.capture`) reads the destination
back. `source.read` and `source.combine` check that the output names this
contract and these inputs and holds only declared tables; `mdm.prepare` checks
each records file against the hash its manifest states. Bookkeeping pins the
worker's runtime per run and hashes the input and output.

A worker reads a reading one stored piece at a time and writes as it goes; it never gathers a whole
file. One long operation over a whole file keeps the lease renewal from running, so the lease is lost
however often it would renew, and the memory it takes goes to swap on the disk.

## Grain: how much Bookkeeping a target uses

Bookkeeping says which work of a run is in flight, who holds it and what is verified, so a stopped run resumes. Each claim,
status read and report is a process, a database session and about a dozen statements, and a hosted store pays a round trip
for each, so choose **the coarsest grain that still resumes**. The Change Journal already resumes by the file (a file recorded
once its merge is verified is skipped on the next run), and a destination's own protection (an immutable artifact store, a
merge lock, a table lock and key, a unique key) makes a lease on it a second copy.

| Grain | What Bookkeeping holds | Resumes at | Gives up |
|---|---|---|---|
| `unit` (when a target names none) | every unit of every step: claim, lease, heartbeat, check, report | the unit | nothing; the most cost |
| `run` | the run's start and its completion only: one run row, no unit | the run: the same run is worked again from its first step | unit fencing, per-unit control records and control-managed parallel claims |

**`grain: run` keeps run control without Bookkeeping unit control.** Set it on
the source target (`off` is not a grain). `rules run` records the run and its
frozen inputs. The loader drives the steps in order through
`rules run --work-run-id <run>` and the worker modules check their own work.
The run ID, state, source and target remain visible to the catalog.

- Bookkeeping holds no unit, lease, checkpoint or per-unit journal event of the run; `bookkeeping status` shows the run and
  no items. MDM, silver and the Change Journal's file and batch records are the same.
- A stopped load leaves the run `running`. The next `load` works the same run again from its first step: a written file is
  written again as the same file, and the Change Journal skips each batch it recorded as merged. A read or combine
  whose output is written is not done again, by this run or by another target's run over the same content with the same
  rules and worker code.
- A run whose work ends in a refusal its frozen inputs always give (`contradictory publications`) is `abandoned`: closed
  for good, never worked or resumed again, kept as evidence and shown as failed in the catalog. It is not open, so no load
  drives it and no guard waits on it; its documents load again in a new run, under inputs the store accepts.
- The loader does the run's steps; `--workers` still splits each step (data-operations Resource sizing (Edgar Intelligence daily-run runbook)), and bundles still load at once (`--bundles`).
- A run reads only its own steps. A target that needs what another target read names the same last rules file and reads
  the files itself, with its own `context` (`extract: [{file: ..., context: ...}]`). Worker checks and retained receipts do not create Bookkeeping unit rows or prove that catalog quality results were published.
- The grain is no part of a source's processing identity: changing it loads no file again.

**Write `grain: run` on every target but a provider capture.** Every other step is a deterministic function of its input and
each destination protects itself, so the run's start and completion are all Bookkeeping needs to hold; a test holds every
target to it. No destination of theirs checks a lease proof, so dropping the lease gives up only that one unit is not done
twice (the destinations refuse a conflicting write themselves). A `capture: provider` target is the exception: its worker
checks the shared provider lease (`provider:sec`), which keeps every capture of one provider, in any run, under one request
rate, and renews its own lease before each request. It runs by the unit, and the shape refuses it at `grain: run`.

**Run a provider capture by the unit**, after the operator permits each request it makes (the request files name them):
`rules run --source <source> --target capture --feed <feed> --input-manifest <uri> --input-sha256 <hash>` starts the run,
`edgar-warehouse workers work provider.capture <run> --reports <uri>` works its units under the lease, and
`bookkeeping finalize <run>` completes it once every unit is verified. Write the capture's `receipts.jsonl` with
[capture_receipts.py](../data-operations/scripts/capture_receipts.py) before a target reads it.

Prove a change of grain before the switch-on, in two steps. First load one delivery at each grain into two disposable stores
and compare every table's row count: MDM and silver agree, the Change Journal differs only by Bookkeeping's per-unit events.
Then load every target once at the new grain on a disposable store (the load jobs, with `STORES` naming that store): a
target whose input the loader cannot resolve stops loudly at its first bundle, and no unit test shows it. Not built: a
grain between the two (one unit a step, or one unit a load).

## Init mode

Use `init` for an empty Bookkeeping database on PostgreSQL 16 or MySQL 8, and for an
already initialized one to bring its checksummed storage to current.
It installs the selected engine's frozen migrations and refreshes restricted runtime grants.
Checksum drift or an untracked schema blocks it. Init creates no run, imports
no history or checkpoints, and changes no Rules, Change Journal or destination
schema.

Select the migration-owner connection through
[Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment)
and pass an existing restricted runtime role. Never use the runtime login as
the migration owner. Check the configured database, selected engine/version
and role before executing; do not print connection secrets. Then run the
selected command and verify the returned migration checksums, five control
tables, runtime privileges and zero imported run/work rows:

```bash
edgar-warehouse bookkeeping init --runtime-role <role>
```

The database defaults to `bookkeeping`. An explicitly approved different name
uses `--database-name <database>` on the command; the selected owner must
target that exact database. Driver setup is in the central connection section.
Keep the existing runtime account's host restriction: MySQL resolves its unique
account and refuses ambiguous same-name accounts rather than widening access.

MySQL's incomplete migration marker refuses normal writes, including cached
callers. Repair an interrupted installation with the same build, then rerun
`init` for each configured runtime principal to restore its grants. Missing
initialized tables or changed installed guards/indexes require owner diagnosis
and restoration; migration does not replace lost control history with empty data.
Qualify populated recovery, both duties, actual index use and completion delayed
past lease expiry. Compare the exact retained receipts/cursors, not just counts.
SQL Server's normal control lifecycle remains deferred; its existing read and
prepared-transition helper checks do not qualify a whole run.

Select one command for the requested state. A destination protects itself
(its own lock, key or immutable store); Bookkeeping's lease is the exclusion of
a second worker on a unit, and its completion authority check is its own.
Neither control-store mode silently provisions a destination or executes work.

## Plan mode

Reuse validation from a verified run only for the matching version, worker
profiles and scope it actually covered. Plan and validate what changed;
reuse of evidence does not grant permission to run.

Read the selected feed's captured manifests, existing stage code and control
configuration. Preserve source mapping/policy and stage order. Prepare the
intended `bookkeeping` section and a version 2 manifest: every configured step
has a separate bounded worklist, exact URI/lowercase SHA-256 references, and
predecessor selectors naming declared prerequisite step/key identities.
Source records stay in artifacts. Lease scopes name actual conflicting work
or write resources; a feed label alone does not prove the right conflict scope.

Audit the control dependency path first using INDEPENDENCE.md. Plan external
worker profiles and frozen specification references; do not add a
source-specific capability to the control registry to fill an execution gap.
Record missing task-protocol support as required implementation work.

Write a reviewable plan bundle in the current workstream: source/feed binding,
resolved datasets, target, proposed Rules body/digest, manifest/reference and
hash, expected counts per stage, processing versions, lease/check declarations,
publication/delivery requirements, retry/resume behavior and capability gaps.
For continuation, reference the original frozen bundle instead of changing it.
Use captured files and read-only inspection; planning does not activate Rules,
submit work or deploy infrastructure. Done means the full requested scope is
accounted for, including explicit blockers, rather than a claimed executable
plan with unsupported stages omitted.

## Validate mode

Load the plan for the same source/feed. If missing, prepare it through plan
mode first. Pin its hash and validate the exact proposed Rules/configuration,
worklist scope and input hashes with the implementation validators. A later
configuration, input or processing-version change invalidates this validation.

Validate loader independence separately from source output correctness using
INDEPENDENCE.md. At unit grain, require an admitted worker report for each
unit. At run grain, verify the worker-produced evidence and the run outcome;
there is no Bookkeeping unit report to admit.

For changed execution behavior, use bounded inputs in disposable PostgreSQL 16
control and destination stores. Verify the selected feed's stage outputs,
accounting, receipts, required publication and journal delivery in that scope.
Exercise interruption/resume, lost acknowledgement, duplicate delivery,
prerequisite holes and stale-worker rejection where applicable. Carry
matching evidence forward rather than rerunning an unchanged proof.
For a control change, include `tests/integration/test_configured_bookkeeping_postgres.py`.
Missing prerequisites block qualification. A generic suite does not prove
the selected source/feed worked, and new test code needs the applicable
scenario approval.

Produce validation evidence containing the source/feed binding, plan/config/
manifest hashes, processing versions, sample bounds, actual run/receipt
references, expected/verified counts, check/delivery results and remaining gaps.
Only mark the requested scope passed when its required work and verification
were exercised successfully. Partial validation stays explicit and cannot
qualify the omitted stages for a run. Validation of an isolated sample is
neither approval to run in another environment nor a Rules activation,
provider request, live publication or deployment authorization.

## Run mode

Read [RUN.md](RUN.md). Apply the validated configuration and submit or
resume its bounded run in the selected environment. Verify that the plan,
validation evidence and frozen inputs still match the requested source/feed.
The run freezes the rules files it is given. Submit
with `rules run`, then run each step's worker and finish with
`bookkeeping finalize` for `grain: unit`; for `grain: run`, use the
[configured loader path](#grain-how-much-bookkeeping-a-target-uses).
A step whose profile has no worker yet is unsupported: report it, and do not invent a command.
Infrastructure rollout belongs here only when explicitly included in the user's
run request and independently qualified.

## Status mode

```bash
edgar-warehouse bookkeeping runs --limit 20
edgar-warehouse bookkeeping status <run-id> --limit 100
edgar-warehouse bookkeeping checks <run-id>
edgar-warehouse bookkeeping leases <run-id> --limit 100
```

Use the runtime connection selected through the central connection section.
`status`, `checks` and `leases` take the run id; `runs` lists them. `status` also returns
`failed_steps`, the distinct step names with a waiting work item, a recorded
attempt and an error. This aggregate omits unit keys and error text; do not copy
`items[].error` into OpenMetadata.

`status`, `checks` and `leases` read the run. For a read-only catalog quality
check, use the [quality evidence procedure](RECOVERY.md#the-version-2-quality-receipt-owner-procedure-measurement);
catalog publish is a separate write. Work on a run (claim, finalize, resume,
delivery) requires readable frozen documents; a completed run is not reopened.

## Recover mode

Find why the run stopped with the [five whys](../data-platform/ROOT-CAUSE.md) before resuming. Use [Recovery decisions](RECOVERY.md)
to choose the path for its grain. At unit grain, `edgar-warehouse bookkeeping resume <run-id>`
reopens it (exit 3 means not complete); verified units stay complete and workers
reconcile earlier effects before writing again. Use [Change Journal](../change-journal/SKILL.md#recover-delivery)
for committed receipt delivery, not run execution.

## Result

Report mode, source, feed, resolved target, bundle/run references, commands,
verification and concrete remaining gaps. Record unsupported commands and
operational assumptions in the current workstream's log. Never present a plan
as validation, or isolated validation as a completed live run.
