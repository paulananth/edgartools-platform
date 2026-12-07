# Fresh configured Bookkeeping

Current acquisition status: the active feeds are those a source document
declares under `acquisition.feeds` (`edgar-warehouse plan resolve-feed`); see
Examples.

The complete supplied plan is the objective. **The current implementation does not yet replace every
legacy caller or qualify a production cutover.**

## Implemented boundary

`edgar_warehouse.bookkeeping.clean` uses only its own control-store connection;
configure it through
[Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
The PostgreSQL 16 control schema has exactly
five tables: `pipeline_run`, `work_item`, `lease`, `checkpoint`, and
`journal_outbox`. Migration checksums live in a schema comment, so they do
not add a sixth control table. No old history or checkpoints are imported.

Runtime may read the tables and execute bounded control functions. It may
not change tables directly, create schema objects, or compact records.
Migration checks inherited privileges as well as explicit grants. An
shared Change Journal has an append-only `journal.event`, which is not another
Bookkeeping root run.

The interface is the task protocol (mastering to-do 20a). `Bookkeeping.start`
freezes a run; workers in their own processes `claim` task envelopes for a
worker profile, `renew` them while they work, check their own result and
`report` it, which completes the unit. `resume`, `status`, `deliver` and
`finalize` complete the set. A step's `operation` names its worker profile.
Control holds no executor, reconciler or check callback, and no branch on a
source or operation name.

- **Envelope:** run, step, key, attempt and lease proof; the frozen Rules
  reference; the resolved input; the intended output; the step's domain checks;
  and an **effect key**, the digest of the Rules reference, step, key and frozen
  unit, which stays the same across retries of the same work.
- **Report:** a worker's output (URI and hash) with its check report, which
  must name exactly this run, step, key, attempt, effect key and output, and
  report every domain check the step names, all true. Control itself checks
  `input.hash` and `output.receipt` (the bytes it can read) and the run checks
  `manifest.hash`, `work.accounting` and `journal.delivered`. An accepted
  report moves the unit from `running` to `verified`. The first of a profile
  in a run pins that profile's runtime digest (`pipeline_run.runtimes`); a
  different runtime later is refused.
- **Issuers:** each profile has a worker role (`bk_worker_<profile>`), granted
  with `bookkeeping grant-profile`. Only a login of that role claims, renews
  and completes the profile's units; a database trigger refuses any other
  completion, whichever finish function commits it.
- **Package:** `packages/bookkeeping` builds the control alone
  (`edgartools-bookkeeping`, with the `edgartools-change-journal` wheel).
- **Events:** control emits only `work.verified`. Domain events go through the
  worker's own Journal intent.

Workers built are the keys of `PROFILES` in `edgar_warehouse/workers/__init__.py`.
The acquisition, source-evidence and per-source capabilities are not in-process
callbacks; each is a worker under its own ticket. Journal delivery uses the
shared Change Journal adapter.

## Rules ownership and lifecycle

The Rules integration (schema, resolver and runner) extends the single
rules documents with the `pipeline` document kind. No other
configuration table is created. The implementation lives in the existing
`edgar_warehouse.rules` package; the parse engine, proof runner and skill
commands reuse it rather than implement another store.

Files remain the authoring surface. `Rules.save` stores canonical JSON and
its SHA-256 as an immutable draft. Proof pins the body digest and input batch
hash, and says whether the run passed; a failing run stays a draft with its
evidence. Versions feeding MDM need a person's approval, which the agent
records in that person's name with their exact words, the evidence it rests
on and the recording login: never without a recorded
test run, and for a failing one only with the person's overrule reason.
Status only moves draft → proven → active → retired. One active version per
kind and name is enforced by a partial unique index.

Activation of source mappings and merge policies requires explicit MDM
governance connections and approval. The idempotent MDM handoff commits
first, followed by Rules activation in a separate transaction. Registration
receipts pin dataset source extracts. A Bookkeeping-only edit does not create a new
MDM mapping. Export retains these receipts along with proof and approval.

`Rules.resolve` exports an active version into content-addressed control
storage during submission. Workers use that frozen export and input manifest,
never YAML or the live Rules database. Retiring a version does not change an
existing run's export. Changing the input reference or operation version
requires a new run. Resume rechecks retained completion evidence; it never
imports a legacy run or invents a missing worklist.

Submission requires the frozen rules: the document as `rules check` accepts it, under the digest of its body.
`rules run` freezes the files it is given and records that digest in the Rules Database.
File → DB → file round trips preserve the JSON digest, not comments or YAML
ordering. Approval metadata is not copied into a mutable authoring file.

## Authoring and input manifests

Each existing source has a `bookkeeping` section; a pipeline with no source,
such as an extract with no merge, is under `rules/pipelines/<name>/pipeline.yaml`. Targets declare ordered
steps, preceding-step prerequisites, work keys, actual conflicting resource
keys, required checks, lease duration, heartbeat interval and retry policy.
Defaults are 120 seconds, 30 seconds, and five bounded attempts with
exponential backoff capped at five seconds and jitter. Unknown options,
capabilities, missing keys and dependency cycles block execution.

A section of `version: 2` lets each step also say how its units are formed
and what each unit's input names, so one writer builds the run's input
manifest from the declaration (`mdm/target_manifest.py`) and a source
needs no writer of its own:

- `units`: `one` (the default), `{slices: {bytes: N}}` (the bundle's
  documents cut into units of at most N bytes, each at most the reading's
  `max_artifacts`), `{groups: N}` (groups of at most N files, N at most 16,
  the composed-slot limit), or `{each: file}` (one unit per document, keyed
  by its pair key, below); a `source.combine` step may also say `{each:
  <step>}`: one unit for each unit of that read step it requires, which its
  `{step: <step>}` reading pairs with (a combination bounded at 100,000
  rows, one per read unit);
- `input`: `contract` (a rules file in the source's folder, default
  `source.yaml`, or `<source>/<file>`: another source's rules file, whose
  digest then joins what each file is processed under as
  `contract:<source>/<file>`), `keys` (for `mdm.prepare`: `table`, `record_column`,
  `dataset`; `record_column` is optional, and without it each row is the
  record) and `readings` (each name `{all: <step>}`, every unit of a
  prerequisite as one list, or `{step: <step>}`, its one unit); for a read:
  - `files`: a pattern over the bundle's document keys (default every one);
  - `beside: {path, sha256}`: read each document's companion instead, at
    the path the template gives, equal to the sha256 the document's receipt
    holds in that field (a request beside its answer), so the pair is
    selected and processed as one;
  - `context`: values per document; text is a template over `{dir}` (the
    key's folder), `{base}` (its name before the first dot) and `{name}`, or
    `{fact: <name>}`, a run fact, `{receipt: sha256}` (the document's receipt
    hash, text), `{segment: <name>, as: text|integer}` (the value of the
    key's `<name>=<value>` folder; the contract's declared type must match)
    or `null` (where the contract's field is nullable);
  - `runfile: <name>`: the step's one document is a run file's canonical
    bytes (a Name Matching is a run file, not a captured document); one unit,
    with no `files`, `beside` or `pieces`;
  - `always: true` (with `files`, one unit): documents every bundle reads, an
    exchange catalog. `load` adds them to each bundle (they count in its
    size); they are read each time, join the processing identity by content,
    and are never what makes a bundle fresh or what the journal records;
  - `bind: {<token>: {fact: <name>} | {digest: <file>}}`: before the contract
    is frozen, every string equal to the token is replaced by the run fact (text)
    or the sha256 of the run file's canonical content; a token the contract
    never carries is refused;
  - `lookups`: `{<set>: {from, table, column, value_column, max_input_bytes,
    max_input_rows}}`, a pair set read from the unit of `from` (an `{each:
    file}` step) with the same pair key, `{dir}/{base}`; a read with lookups
    is cut into groups or each file, one composed slot per document. `over:
    all` in place of that reads every unit of `from` (1..256) in one reading,
    so a large shared file is read once per bundle, not once per group (a 6 MB
    Name Matching reads in 0.56 s whatever the number of keys; `value_column` may
    then be left out for a plain set). Or every set `{file: <name>}`, given whole by a run file;
  - `references: {<reference>: {file: <name>}}`: a reference the contract
    leaves empty (an approved scope), filled from a run file;
  - `pieces: {step: <combine step>}`: one unit reading that step's verified
    output piece by piece (read version 4).

**A run reads its own steps only.** A target that prepares no publication has no
`mdm.prepare`. The target is part of what each file is processed under, so two
targets over the same files (a source's two Dataset Contracts) each process them.
A manifest written from a capture names it (`capture`, the capture's run id); the
run's submission keeps it.

A target may declare its run's own inputs, `run: {facts: [names], files:
[names], projections: {<file>: [parts]}, matches: [{file, path, to}]}`:
`projections` names the top-level parts of a file that count toward the
processing identity (the rest, such as the capture a Name Matching was built from,
moves nothing); `matches` ties a file to the capture (`to: receipts_sha256`: the
file's dotted `path` must equal the sha256 of the capture's receipts file, else
the manifest is refused as not counting this capture). Facts are what the
operator gives (`--fact name=value`, a JSON value or text) and files are JSON files from outside the capture (`--file name=path`), for
`mdm prepare-capture`. A run that gives other ones is
refused; each file's and each fact's digest joins the processing identity and the run's ids.

The writer forms these for `source.read` and `source.combine` (one unit:
the contract over its readings), and the publication steps `mdm.prepare`,
`mastering.merge` and `journal.record`. A receipt names its document by `key`
(the bronze layout) or by `file` (a path inside the capture folder).
Both are checked when the section is validated and stripped before the
engine sees the steps, so a run's worklist rules are unchanged. Adding them
changes the source's digest, so the Change Journal treats its files as not
yet processed under these rules once.

Input worklists belong to the source. They contain identifiers and references,
not business records:

```json
{
  "version": 1,
  "units": [{
    "keys": {"batch_id": "batch-1", "consumer": "mastering/<kind>"},
    "input": {"uri": "s3://bucket/prepared/batch-1.json", "sha256": "<64 lowercase hex characters>"},
    "output": "s3://bucket/control/receipts/batch-1.json",
    "cursor": {"offset": 0}
  }]
}
```

An MDM input artifact contains `{"version":1,"command":{...}}`, an existing
Merge Stage command without `run_id`, preview flags or lease proof. Records
must agree with the source extracts frozen in the Rules registration receipt.
A publication input contains `version`, `batch_id`, `consumer`, and an exact
`destination`. Authority is supplied separately by the worker, preserving
the business batch id and request hash on retry.

Version 1 worklists retain their original interpretation and frozen digest:
every configured step gets the listed units. Version 2 declares a separate
bounded worklist for **every** configured step, with independent keys, output
URIs, cursors and counts. A later input may either be an exact URI/hash or
name a unit in one of its declared prerequisites:

```json
{
  "version": 2,
  "steps": {
    "archive": [{
      "keys": {"artifact_id": "batch-1", "destination": "s3://bucket/prepared/batch-1.json"},
      "input": {"uri": "s3://bucket/source/batch-1.json", "sha256": "<64 lowercase hex characters>"},
      "output": "s3://bucket/prepared/batch-1.json",
      "cursor": {"offset": 0}
    }],
    "merge": [{
      "keys": {"batch_id": "batch-1", "consumer": "mastering/<kind>"},
      "input": {"from": {"step": "archive", "key": "batch-1"}},
      "output": "s3://bucket/control/receipts/batch-1.json",
      "cursor": {"offset": 0}
    }]
  }
}
```

A unit that needs many prerequisite outputs (a fan-in) composes its input:
a frozen document in which every value that is exactly `{"slot": "<name>"}`
is filled with that slot's verified output. A slot names one unit, an ordered
list of 1 to 256 units, or a nested composed document (one level), whose
filled document's reference fills it:

```json
{"compose": {
  "document": {"version": 1, "contract": {"uri": "...", "sha256": "..."},
               "readings": {"main": {"slot": "main"}, "catalog": {"slot": "catalog"}}},
  "slots": {"main": {"step": "read_main", "key": "unit-0"},
            "catalog": {"step": "read_catalog", "key": "bundle"}}
}}
```

Every slot is used and every used slot is declared; each unit is an existing
unit of a declared prerequisite (1..16 slots, 1 MiB). Control fills it from
reverified receipts and stores the filled document, named by its sha256,
under `inputs/` beside the unit's output, only when it hands the work to a
worker; a check recomputes the same reference without writing. Workers
receive an ordinary input reference. An input that is none of a reference,
`from` or `compose` blocks.

This example requires corresponding configured `archive` and `merge` steps;
`merge.requires` must include `archive`. Input selectors use the rendered
work-unit key, not a position or latest-output query. Missing or unknown
steps, absent upstream units, forward references and undeclared dependencies
block submission before a root is created. Empty stages require explicit
`allow_zero_work` even when other stages contain work.

Stage barriers retain their configured order: every prerequisite's unit must
complete before a dependent step can claim work. The stored unit and input
manifest keep the immutable selector. Workers resolve it to the retained
receipt's output URI/hash after checking the output bytes against that hash.
A missing receipt or corrupt output blocks execution rather than discovering scope or repeating committed work.
Capabilities still receive an ordinary input reference, so their existing
versions and business idempotency keys are unchanged. Separate publication
intent worklists can follow a merged batch without treating its commit receipt
as a publication command. Final MDM verification checks the MDM worklists
and exact required consumer set.

MDM work is done by a worker profile, never by control. `mastering.merge`
takes one MDM input manifest (contract version 2; a batch's records file sits
beside it) and merges it one file at a time under one database lock; a retry
skips a file already committed. Its receipt names each file and its record
count, and its own check reads the same rows back and reports
`mdm.committed`. MDM publishes nothing: a reader pulls the masters changed
after its own checkpoint.

MDM steps must lease `mdm:consumer:<command consumer>`; publication steps
must lease `mdm:publication:<consumer>`. Configured batch/consumer keys must
agree with the immutable command. Additional declared resource scopes are
allowed.

Lease acquisition sorts resources, rolls back a partially acquired set on
contention, and increments tokens on takeover. Ownership checks use database
time. Bookkeeping completion has its own deferred authority check. A destination
is protected by its own lock, key or immutable store, not by a lease check inside
its transaction. Transactions in different databases are explicitly separate.

Verified completion and its outbox intent commit together. Delivery uses an
idempotent exact-envelope key in the Change Journal. Lost sink acknowledgements
cause duplicate delivery and reconciliation, never premature completion.
Ordered checkpoints advance only through the contiguous verified prefix.
Completion requires expected-work accounting, configured checks, and all
required journal acknowledgements. Empty work requires explicit configuration
and a verified input manifest.

Owner-only compaction defaults to 30 days. It retains run summaries,
checkpoints, receipt references and lease tokens; pinned or incomplete runs
and pending journal deliveries are retained.

## Local use

Use [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment)
for local store provisioning, role selection and manifest storage. Local
provisioning creates empty stores with restricted logins under NOLOGIN owners
and refuses to adopt databases owned by another workstream.

Change an existing control database only when explicitly authorized, using
`bookkeeping init --runtime-role <role>` and `rules init` under the owner
duty (`CONTROL_URL` of the owner file); each is the whole step, on a fresh store and again when a
later schema file arrives. `change-journal init`
remains a separate owner-authorized operations. They do not populate business or
source data. Resource checkpoint and request authorization migrations retain
the five-table control boundary; see
[Change Journal](../change-journal/SPEC.md) for their transaction/recovery contract.

```bash
edgar-warehouse rules check --source <source>
edgar-warehouse rules register --source <source>
edgar-warehouse rules run --source <source> --target <merge target> --input-manifest <URI> --input-sha256 <SHA256> --limit 100
edgar-warehouse rules run --source <source> --target <merge target> --resume-run-id <UUID> --limit 100
edgar-warehouse bookkeeping status <UUID>
edgar-warehouse bookkeeping runs --state waiting --limit 100
edgar-warehouse bookkeeping checks <UUID>
edgar-warehouse bookkeeping leases <UUID>
```

`bookkeeping status` includes a safe `failed_steps` summary: distinct step
names whose waiting work has a recorded attempt and error. It omits unit keys
and raw error text; keep `items[].error` within Bookkeeping.

Activation of mappings requires the separately selected governance duty.
A source with a feed of its own declares its acquisition authority in Rules;
one that reads files another source's feed captures declares none. Neither
needs a legacy registry connection. The explicit `Rules.activate` Python
legacy registry argument remains for original-stack handoffs. No real rule
versions are approved or activated by this implementation task.

## Rules for changing a control operation

Follow these when a change touches how a control operation validates, claims, expands or completes work.

- **Admit and freeze definitions once, and have the database enforce them.** The frozen identity of the configuration, runtime and rules, a
  unit's identity and descriptor, and its parent lineage do not change after admission. Guards on those fields must refuse an update, delete or
  truncate (a numbered migration adds them, in the existing layout); the migration owner owns the tables and guards, and the runtime role neither owns them nor inherits the owner. A stored digest
  alone protects nothing against a caller who can rewrite both the definition and its digest.
- **An ordinary operation validates the run header and the unit it acts on,** read by key (a generated unit also reads its sealed parent or batch commitment); full reconciliation belongs at admission, audit
  and recovery, and final completion re-checks that the audited scope and evidence did not change before it commits. A new validation
  path applies to new runs only; an old run drains without conversion. Say what moves: a corrupt row that no operation touches is found when it is used or audited, not on the next unrelated call.
- **Publish generated children in one transaction:** lock the parent and run, verify current authority, insert the whole deterministic
  batch (the first admission rejects a collision), seal its accepted count, raise the expected-work count, then commit. A replay of a committed batch changes nothing; a conflicting replay is refused.
- **A lease check and the state change are one conditional update** or one transaction holding the row lock, never a read of authority
  followed by an unconditional update. Fanout and completion take locks in one order.
- **A full audit reads one snapshot** (one statement, or a short read-only repeatable-read transaction); separate reads at the default
  isolation can straddle a committed fanout. A restricted function that bypasses a guard locks its search path to trusted schemas, and
  public execute is revoked, so it is no second way around the guards.
- **Qualify before removing a check.** Run the exact path as the restricted role: rejected definition updates, deletes, truncation and guard
  replacement; two concurrent fanouts, replay after an uncertain commit, zero-child sealing, failure between each fanout statement, expired
  or replaced leases, stale tokens, completion racing a fanout; recovery finding missing or extra definitions, broken lineage and wrong
  sealed counts. Measure 100, 1,000 and 10,000 units with the same stubs, recording SQL calls, rows fetched and latency per operation: the
  target is bounded reads for an ordinary operation and roughly linear total control work, with fanout contention recorded apart.

## Verification and remaining acceptance

Mandatory PostgreSQL acceptance has no prerequisite skips:

```bash
uv run --extra mdm --extra s3 pytest tests/integration/test_configured_bookkeeping_postgres.py
```

It runs restricted logins against a disposable `postgres:16-alpine`, testing
independent concurrency, shared-resource contention, renewal/takeover, stale
authority, multiple-resource rollback, ordered checkpoints, commit expiry,
lost acknowledgements, duplicate delivery, journal failure, bad manifests,
processing version drift, zero work, retention, actual Merge Stage commits,
and publication verification failure/recovery. Source files validate against
the same control contract; an unseen source runs without registry edits.

The canonical local PostgreSQL 16 instance was provisioned with empty
`bookkeeping` and `rules` stores, restricted runtime logins, and NOLOGIN
owners. Its control schema has five tables and zero runs; Rules has zero
versions. Acceptance fixtures use separate disposable containers, not these
stores. No AWS state, old Bookkeeping data or active Rules versions were changed.

New submissions print their durable run id on stderr before execution while
leaving result stdout as JSON. `bookkeeping runs` is bounded and also lets an
operator find the root after a lost submission acknowledgement.

Still required before the supplied plan is complete:

1. Convert all existing warehouse orchestration, source discovery/parse, silver,
   legacy MDM and MDM RunCoordinator callers. They currently retain
   their old control interfaces. The fresh runner is an additional path, not
   a completed replacement.
2. Reconstruct each source's document worklists and tracking scope from source-owned
   immutable manifests. Do not relocate source records into the five control
   tables or import old control checkpoints.
3. Bind capture acquisition fences and parse/silver/gold operations to shared
   capability descriptors, preserving current stage order and entry points.
   `artifact.copy` must not be presented as provider API capture or parsing.
   Version 2 supplies stage-specific worklists and verified-output input
   chains. The business acquisition and transformation capabilities still
   need integration; the transformation used in acceptance is a test fixture.
4. Finish the Rules proof evaluator and runner integration with Claude's
   source engine; qualify each live source end to end, including native source
   continuity, alongside the unseen source and platform jobs.
   MDM dataset registration currently belongs to source documents; platform
   documents declaring their own MDM contracts still need an explicit handoff
   receipt before they can execute mastering.
5. Qualify hosted publication and an isolated full-pipeline build, then
   prepare a reviewed AWS cutover. Retire the old database separately.

No AWS rollout, legacy database reset or retirement is performed here.

## Examples

- Acquisition: the Company target carries no capture step; capture belongs to
  the configured capture worker (L8). The Company route is in
  `docs/company-only-acquisition.md`.
- Workers: the keys of `PROFILES`; the SEC Company and acquisition workers
  belong to mastering to-do 20c, Person to 20d.
- A manifest consumer key: `"consumer": "mastering/company"`.
- The live sources qualified end to end: SEC and GLEIF.
