---
name: change-journal
description: Initialize the independent Change Journal, plan or validate journal event delivery, inspect receipts and coordinate owner-controlled delivery recovery. Enforce a journal-only dependency boundary; loaders, source interpretation, Rules approval, work execution and producer outboxes remain outside the journal.
---

# Change Journal

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

> Part of the **data-platform** skill, installed as one package with its
> commands. Start there for setup (install, stores, `bezalel doctor`)
> and for the whole flow; this skill holds one step's detail.

**Modes:** init, plan, validate, deploy, status, recover-delivery.
The journal records immutable events and verifies durable delivery. It owns no
loader, acquisition policy, work scheduler, business verifier or producer outbox.

A failure, a surprise or two readings that disagree: find the root cause first, by the [five whys](../data-platform/ROOT-CAUSE.md), silently, and report the conclusion.

## Shared rules

Follow [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops) for
approval, Rules activation, provider requests and credentials. Follow
[Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops) for
configuration-only work and what may appear in a public report. A receipt,
active feed, validated envelope or store login proves no permission. The
producer retains its own authority for work and delivery; the Journal
records the producer's evidence without granting authority.

## Start here: verify a receipt or recover delivery

1. **Match the scope.** Use this entrypoint for an existing event, retained
   receipt or committed delivery intent. Take the original producer, event
   key, root run ID and envelope or receipt. For a processed file, take the
   loader's exact source, file key, content SHA-256 and processing identity
   ([file selection](#skipping-and-forcing)). Confirm the original Journal
   destination and [connection duty](../data-platform/CONNECTIONS.md#database-connections-and-duties).
   Stop if the identity, destination or required authority is missing.
2. **Inspect and verify.** Use `bezalel change-journal status` for
   counts and `bezalel change-journal events --run-id <run-id> --limit 20`
   for bounded receipt inspection. Compare the receipt with the producer's
   exact event before `bezalel change-journal verify <receipt.json>`.
   Success returns the verified receipt. The loader uses exact processed-file
   lookup; an aggregate or a missing page entry cannot establish it.
3. **Recover only committed intent.** For a stopped session, start from the
   [source log](SPEC.md#resume-from-the-source-log). Read [Recovery](#recover-delivery)
   and its independence boundary. The owning producer retries the same envelope
   at the same destination. For Bookkeeping's outbox only, use
   `bezalel change-journal recover bookkeeping <run-id> --limit 20`.
   Exit 3, a delivery error or mismatched evidence leaves delivery unresolved.
   Stop and name the owner and blocker; do not restart source work.
4. **Hand off the result.** Give the producer the verified receipt or blocked
   delivery status; acknowledge intent only after exact readback. Data
   Operations combines delivery with run and destination evidence to report
   load completion. Use [Init](#init) for store setup, or [Plan](#plan) and
   [Validate](#validate) for a changed Journal contract.

## Decisions, artifacts and handoffs

| Decision or artifact | Owner | Handoff |
|---|---|---|
| Canonical event, append-only storage and exact durable receipt | Change Journal | Take an envelope with a producer, event key, bounded metadata and evidence references. Return the original receipt for an identical retry; refuse different content under the same key. Verify exact storage, not the evidence URI's business contents. |
| Processed-file skip contract | Change Journal owns recorded evidence and exact key lookup; the configured loader supplies the processing identity and selects work | Look up a source/file key/content hash/processing identity. Return whether that exact event exists, and the identities a source's events name with a run of each. The loader finds which identities are its target's and uses the result to select files; the Journal does not read Rules or schedule a run. |
| Source completeness, verified effects and delivery intent | The producing worker or store; [Bookkeeping](../bookkeeping/SKILL.md) owns its control outbox | Supply the event and evidence from the owning procedure and acknowledge its intent only after matching readback. Pre-effect authorization events retain the producer's separate gate; a receipt is never permission to make a request. |
| Delivery interruption | The producer owns recovery of its committed intent; Change Journal verifies replayed delivery | Retry the original key and envelope. If the Journal is unavailable or evidence conflicts, leave delivery pending. Do not restart the source or invent an event to clear the backlog. |
| Load outcome and operational recovery | [Data Operations](../data-operations/SKILL.md); [Production Support](../production-support/SKILL.md) diagnoses | Carry the relevant Journal receipt plus the run and destination evidence. Operations reports what completed and decides authorized replay or force through its loader procedure. |

See the [shared ownership index](../data-platform/OWNERSHIP.md) for both sides of each handoff.

## Skipping and forcing

**A load takes only new files** (operator, 2026-12-22: "skip and load only the new files"). The loader skips a file when
the journal holds its source, key and content hash from a run of the same target, under whatever rules. A changed rule, pin
or run input reaches the files already loaded only through [Force publish](#force-publish) of the targets it changes: name
them, with their time, in the ticket of the change.

Each record names the rules it was read under by its **processing identity**: the digest of what the run's one target reads
those files under, and nothing else.

| In the identity | Not in it |
|---|---|
| The target's steps and the contracts they read with | Another target, dataset or table of the source; how a unit is held, its slice size, a bound on its work |
| The Dataset Contract it prepares, with its quality rules | The contract's words; the owner and the certification |
| The shape, key, load mode and checks of each table it lands | A table's words, sensitivity, links and indexes; a derived table (registering its build names what it rebuilds) |
| Its dataset's matching rules, and the sources ranked above it | A source ranked below it; an entity type's version label |
| For a target that merges: the engine settings a merge reads | Those settings, for a target that only lands; the fields a shown name is read from |
| Each reference pin and identifier type those name; run facts and files | A pin or a type none of them names |

Build it from the objects the run holds, never from a folder: a folder also
holds what other targets read. A section no one has placed counts, or is
refused, until someone says it is unread. After changing what the identity holds,
prove both directions on the real rules: change one unread thing and count the
targets that move (none), then one read thing (only its readers). The target is
part of it, so an identity belongs to one target: Bookkeeping's record of a run that wrote under it says which. An identity
whose run Bookkeeping does not hold skips nothing. A Merge Stage
batch is keyed by the identity its files were read under. A target with `record: false` has no processed-file
receipt to skip against.

### Force publish

Data Operations owns [Force publish](../data-operations/SKILL.md#load-a-capture).
The loader bypasses the processed-file lookup for that explicitly authorized
replay and the worker records `files.forced`; the Journal neither starts it
nor changes the original receipt.

## Required independence

The journal package and standalone CLI may depend only on their own code, pure
shared envelope primitives, the standard library, SQLAlchemy and the PostgreSQL
driver. They must start and operate without Bookkeeping, Rules, MDM, acquisition,
Silver, source loaders or parser libraries. No producer registry, callback or
source-specific branch belongs in the journal.

Read [INDEPENDENCE.md](INDEPENDENCE.md) before implementation, architecture
validation or selecting a delivery-recovery path. It describes module ownership,
the isolated-package tests and exactly what journal verification proves.
The [contract](SPEC.md) defines envelope and storage
semantics. Resolve the skill's physical path when following relative references.

## Inputs and commands

Init operates on the whole fresh store. Other modes use the provided
producer/event key, receipt, run id or bounded metadata filters as appropriate.
Source/feed are opaque event labels and optional inspection filters: the journal
does not resolve an active feed through Bookkeeping or query a Rules document.
A new producer/source/feed needs no journal code change when its envelope fits
the versioned contract. Source authority and completeness remain producer duties.

Use the independent wheel in a dedicated virtual environment as described in
[INDEPENDENCE.md](INDEPENDENCE.md). For repository development, the same CLI is:

```bash
bezalel change-journal --help
```

The standalone CLI exposes init, status, events and verify. The warehouse
CLI adds application-owned outbox recovery; its other imports are not evidence
of standalone Journal independence.

## Init

Use init for an empty Journal database on its selected PostgreSQL, MySQL
or SQL Server target, and for an already initialized one to bring its checksummed
storage to current. Qualify the actual selected engine and independent installation.
Select the journal's separate migration-owner and restricted runtime duties
through the [connection duties](../data-platform/CONNECTIONS.md#database-connections-and-duties).
Confirm the exact database, engine version and roles.
Journal connections never fall back to Bookkeeping, Rules or MDM.

```bash
bezalel change-journal init --runtime-role <role>
```

The database defaults to `change_journal`. On either command, an explicitly
approved different name uses `--database-name <database>`; the selected owner
must target that exact database. Driver setup is in the central connection section.

Select the command matching store state. Read back migration checksums, the
engine's Journal-owned event storage/readback objects, restricted grants and event count.
Checksum drift, the wrong database, or an untracked `journal` schema refuse.
The journal shares the control database with Bookkeeping, each in its
own schema ([CONNECTIONS](../data-platform/CONNECTIONS.md)); their tables, and a
hosted instance's own extension schemas, sit beside it and never refuse it.
An initialized store whose event table disappeared requires restoration;
rerunning migration must refuse rather than create apparently fresh history.
Include that refusal in populated owner-recovery and installed-CLI qualification.

## Plan

Plan and validate only when the journal's code, its schema or an envelope
version changes; a producer using the journal as it stands needs neither.

Record the requested journal scope: event schema version, producer keys,
metadata labels, exact envelope/evidence hashes, expected delivery count,
restricted journal connection and the owner of each local delivery intent.
Use bounded retained envelopes or fixtures. Plan mode performs no provider
request, Rules approval, Bookkeeping execution or live event append.

Producer workflow planning is outside the journal. The pipeline-evidence
helper is `bezalel plan workflow` (in
`bezalel.application.journal_evidence`); it is not a journal operation or
proof that Bookkeeping itself is decoupled. Use it only for an explicitly
requested producer workflow under that workflow's authorization and qualification.

## Validate

For changed Journal behavior, follow [Testing](../testing/SKILL.md) and obtain
the required scenario approval before writing test code. Use disposable
PostgreSQL and restricted append/read roles. Run the independent wheel in
a clean environment with producer and domain imports blocked. Required tests:

```bash
uv run --extra mdm pytest tests/architecture/test_change_journal_independence.py
uv run --extra mdm pytest tests/integration/test_change_journal_independence_postgres.py tests/integration/test_change_journal_postgres.py
```

Missing prerequisites fail; no qualifying skips. Verify migration restrictions,
append-only storage, unseen labels, canonical hashing, identical/conflicting
keys, concurrent delivery, bounded inspection and exact receipt readback.

When integration changes, also run the affected acquisition, source-evidence,
MDM and Bookkeeping recovery suites. Those qualify owner behavior and delivery
across the journal interface; they are not dependencies of journal execution.
For owner integration, [prove retry and selection separately](SPEC.md#prove-retry-and-selection)
using the configured worker path.
Record hashes, role/version evidence, expected/verified counts and failures.
Distinguish isolated core qualification from owner integration and deployment.

## Deploy

Apply only Journal-store provisioning or migrations authorized for the exact
environment and qualified by matching validation. Use the separate-owner init
path. For AWS work, follow [AWS and Snowflake Operations](../aws-snowflake-operations/SKILL.md);
there is no Journal-only rollout command. Feed promotion, Rules activation
and producer backlog recovery are separate actions.

## Status

Add `--source <source>` or `--feed <feed>` to `status` or `events` only as
inspection filters. Use `events --after <event-id>` to page inspection,
never to establish a completion watermark.

## Recover delivery

Inspect the exact retained receipt and the owning producer's committed intent.
Use the original destination and the producer's authorized recovery path.
The owner retries the original key and envelope and acknowledges only exact
durable readback. If the Journal is unavailable, the evidence conflicts or the
owner cannot verify it, leave delivery pending and name the blocker.

Read [INDEPENDENCE.md](INDEPENDENCE.md) before selecting the recovery path.
For Bookkeeping recovery, exit 0 means `pending_deliveries` is zero and
`delivery_error` is null. It is not a producer completion verdict.

The recovery command drains only Bookkeeping's control outbox. A mastering
worker can record merge batches, but that is not an MDM publication outbox
for this command to drain. MDM readers pull changes using their own checkpoints.

The application composes recovery in `application.journal_recovery`, outside
the Journal core. It retries committed intent only, never source execution or
historical backlog under another root.
For a stopped session, [resume from the source log](SPEC.md#resume-from-the-source-log).

## Result

Report the bounded scope, verified receipts and pending or blocked delivery
with its owner. Keep exact envelope and receipt details in the authorized
record; use counts or invented examples in public reports. Delivery proves
durable Journal storage, not producer completion. Distinguish local contract
proof, producer integration and deployed readback.
