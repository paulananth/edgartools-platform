# Change Journal and Change Propagation

Current acquisition status: the active feeds are those a source document
declares under `acquisition.feeds` (`bezalel plan resolve-feed`). See Examples.

Change Propagation is the canonical name for diff processing. Ownership is:

| Owner | Durable responsibility |
| --- | --- |
| Bookkeeping | Root runs, configured work, scoped leases, checkpoints, retry/recovery and transaction-local delivery intent |
| Rules | Source/feed policies, versions and coverage; evidence of exact-digest proof, operator approval and activation |
| Change Journal | Immutable decisions, transitions and verified outcome receipts |
| Source/destination stores | Source bytes, manifests, business attributes and committed business effects |

## Empty journal and receipts

### Independent implementation boundary

The journal core contains only `store.py`, `database.py`, `cli.py`, exports and
checksummed SQL migrations. Its warehouse dependency is the pure
`control_contract.py` module. It imports no Bookkeeping, Rules, MDM, acquisition,
Silver, loader or parser implementation. Standalone `bezalel-change-journal`
provides init, status, events and verify. The warehouse CLI adds
owner-controlled delivery recovery outside the core.

Provider capture belongs to `acquisition.capture`; policy/registration authority
to `rules.acquisition_authority`; source inventories to `application.source_evidence`.
Mastering workers can record committed batch evidence; the MDM publication
reader uses its own checkpoint. The application composes recovery through
`application.journal_recovery` and workflow evidence through
`application.journal_evidence`. These integrations call the Journal interface;
the core does not import or instantiate their owners.

Independent-package architecture and PostgreSQL acceptance tests prove this
boundary. `packages/change-journal` builds the independent journal wheel with
SQLAlchemy and the PostgreSQL driver as its only direct dependencies. Install
it in a dedicated virtual environment; its `bezalel` namespace overlaps
the full warehouse distribution. See the
[installation and verification boundary](INDEPENDENCE.md).
The full warehouse distribution still carries its other commands' dependencies.
No container rollout or package publication is included in this refactor.

On PostgreSQL, the `journal` schema contains exactly one append-only
event table (`bezalel/change_journal/migrations/schema.sql`). Checksummed migrations
are recorded in its schema comment. Migration and runtime connections are
separate. Runtime has only schema usage and bounded append/read functions;
direct table/sequence privileges and mutation functions are refused.

Select the journal's own connection and separate duties through
[Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
Neither duty falls back to Bookkeeping, Rules or MDM. Apply with:

```bash
bezalel change-journal init --runtime-role <role>
```

For an already initialized, checksummed schema, run `change-journal init
--runtime-role <role>` again with the same separate owner connection (`CONTROL_URL`).

The version 1 envelope contains `producer`, original `event_key`, root
`run_id`, `source`, `feed`, identifier-only `scope`, `event_type`, UTC
`occurred_at` and bounded exact URI/SHA-256 `evidence` references. It contains
no source records/business fields. UTF-8 sorted compact JSON defines the
canonical SHA-256. Receipt fields are `id`, `canonical_hash`, `recorded_at`,
and `event`. Uniqueness is `(producer,event_key)`: an identical retry returns
the original receipt; different content fails. `append`, `get`, bounded
`list` and `verify` are the shared Python interface.

`verify` checks canonical hash and exact durable read-back; it does not prove
the business contents of an artifact. Owner verifiers do that. The bounded
event-id inspection cursor is not a completion watermark: concurrent insert
transactions may commit out of order. Producer completeness comes from frozen
manifests and the producer's verified checks, not an event listing.

## Transaction and recovery boundaries

At unit grain, Bookkeeping's verified progress, checkpoint advancement
and control delivery intent commit together. Resource checkpoints use the same run progress table: their
leased resource is unique across runs, and each frozen unit names its expected
prior `revision` and `position` in `cursor.resource_checkpoint`. Advancement
is one position at a time, requires the current resource lease and cannot skip
earlier unverified work. Compare-and-swap rejection rolls completion and
intent back. There is no import of an old cursor; an explicit baseline begins
at position -1/revision 0 over verified source-owned input manifests.

The Journal transaction is separate. The producer reads back the exact
receipt before acknowledging delivery. A lost acknowledgement retries the
same key/envelope; it does not rerun business work. Mastering workers record
committed batches by source, processing identity and content hash; stored
evidence references, not business fields, identify the effect.

Configured `provider.capture` validates its frozen task and live lease through
public Bookkeeping renewal, appends and reads back the Journal authorization,
then renews immediately before each GET. Journal failure or lease takeover
blocks the request. Bookkeeping holds no domain authorization hook or intent
table; no atomic transaction spans control, Journal and HTTP.
The [provider access gate](../data-platform/SKILL.md#hard-stops) applies before
the request; an authorization receipt records evidence, not permission.
Authorization and outcome use separate producers, `acquisition` and
`acquisition.outcome`, each retaining the logical effect key. Conditional 304 results
must link verified prior source bytes and pass current completeness; they
never fabricate an empty capture. Deferred requests remain pending. The
immutable capture snapshot and output receipt at the frozen destination
reconcile after a lost completion acknowledgement without another GET. A crash
before a complete durable snapshot may repeat the GET. No storage listing
establishes success. This worker is qualified offline for bounded HTTPS JSON
objects. Source producer manifests, continuation expansion, live provider proof
and exact Rules activation require separate integration and qualification.

### Resume from the source log

Use Data Platform's [Resume record](../data-platform/RESUME.md#the-record).
In `Phase`, link the producer, root run and original envelope or receipt
references and hashes. Bound the event range by the producer's expected
keys and count, not the Journal's latest event ID. For processed files, link
the frozen source, file keys, content hashes and processing identity. Identify
the original destination by its configured duty, never by logging its address.
Record verified, pending or blocked delivery and the owning `Next action`;
read receipts and retry state from the Journal and producer outbox, not
from copies in the log.

- **Reuse:** Match the original intent and receipt at the original destination.
  A verified, acknowledged delivery needs no retry. If acknowledgment is
  pending, the owner recovers the exact committed event; a matching receipt
  is reused and no business work is repeated. A not-yet-delivered intent
  still needs append and readback through that same owner.
- **Invalidate:** A different file hash, or a forced run under another processing identity, reopens only
  the affected processed-file claim and its dependent handoff. The loader
  evaluates the new key; the original receipt remains valid for its own
  scope. A new event or destination is not a retry of the original.
- **Block:** If the original intent, required receipt or scope cannot be
  verified, the Journal is unavailable, content conflicts under the same
  key or recovery lacks authority, keep delivery pending or unverified.
  Name the blocker and its owner rather than skipping the action or
  changing the frozen evidence.

Resume the first unfinished action under its producer: Bookkeeping recovers
its own control outbox and other producers retain their own recovery paths.
After exact acknowledgment, give Data Operations the delivery evidence for
its separate run and destination verification.

### Prove retry and selection

Use bounded invented inputs and a disposable Journal with restricted duties.
Reuse configured workers and fixtures; change the inputs rather than adding
producer branches to the Journal. Record three independent results:

1. **Exact retry.** Deliver the same envelope twice. Read back one durable
   receipt with the original ID, canonical hash, content and recording time.
   Different content under the same producer and key must leave it intact.
2. **Different processing.** Prepare matching captured inputs against recorded
   keys, then change only the processing identity. Verify neither delivery
   selects work, a new file and another target select the expected keys, and a
   forced load selects every one. Read back the original receipts unchanged.
   Selection is not proof of execution or a destination effect.
3. **Delivery-only recovery.** Stop a committed producer intent before its
   delivery is acknowledged. Read back the pending intent and stored business
   effects; invoke the producer's delivery recovery without its worker path.
   Verify the exact delivered keys, zero remaining intent for the tested
   scope and unchanged destination records and execution attempts.
   Bookkeeping's control-outbox proof is at unit grain; keep any run-grain
   continuation and final run verification separate.

## Which files a run processes

A run processes only the files its target has not processed, under whatever rules
([what a record holds](SKILL.md#skipping-and-forcing)). A changed rule reaches
the files already processed only through a forced run. The unit is a
whole file, never a field or a record inside one (a reader finds record-level
change by pulling the masters changed after its checkpoint).

- A capture target ends at capture: it keeps files and processes none, so it
  has no `journal.record` step. The step ends the target that processes the
  files (reads, masters or lands them), and a source with no such target has
  recorded nothing.
- The target's last `journal.record` step follows the preceding configured
  work. Use [Bookkeeping's grain-specific verification](../bookkeeping/RUN.md#verify-or-continue)
  for check coverage; the processed-file receipt is not independent proof.
  It appends one `file.processed` event per file the run named, producer
  `change-propagation`, its key `file.processed:<source>:<identity>:<sha256>:<file
  key>`, its time the run's own (a retry appends the same event). Its verifier
  reads every event back.
- A manifest writer asks `journal.found(producer, keys)` (up to 10,000 keys,
  each joined on the unique `(producer, event_key)` index) under the present
  identity. For files still left it reads the source's other identities
  (`journal.key_prefixes`, with a run of each), keeps its own target's by
  Bookkeeping's record of those runs, and asks under them too. It names only the
  files without an event; when none is left it starts no run.
- `--all` names every file; its events say `forced: yes`.

## Rules and source-owned evidence

The rules files are the only configuration owner. A run's frozen rules are read back by hash during
submission and recovery.
Acquisition proof must qualify every declared feed and its required producer
counts. [Rules approval and activation](../data-platform/SKILL.md#hard-stops)
are separate from Journal evidence. Dataset registration can pin an approved
Rules envelope. Unchanged source
mappings retain their mapping versions and registration evidence.

`source.evidence` verifies immutable source-owned revision, conflict,
resolution, exclusion, import, producer and explicit empty-scope manifests.
Original producer keys are frozen in work-unit keys. Revision manifests pin
raw/canonical/domain evidence and parser/schema/configuration versions; full
snapshots require scope-completeness evidence. Imports verify foreign bytes
before local immutable writes; resolutions and exclusions require operator
role, reason and authorization evidence. A producer's zero count still needs
verified scope-completeness evidence.

The `source-manifest-v2` capability requires a typed `scope.complete` document
with exact source, feed, scope and required producer identity. Its member
inventory declares artifact references, format (`bytes`, `json-array` or
`ndjson`), count, business key fields and the SHA256 of sorted canonical key
tuples. Verification reads the actual immutable members, checks counts and key
digests, and rejects repeated artifacts or business keys. Captured byte members
also satisfy the approved feed completeness policy. Full revisions include
their raw artifact in this inventory. Revision predecessors must match an
actual verified Bookkeeping receipt with acknowledged journal intent, the
exact leased resource, scope and preceding checkpoint comparison. Unverified
work declared for that scope in the predecessor root blocks advancement.
A zero scope requires a real typed empty
inventory; an opaque evidence object cannot certify zero work. Row inventories
describe source-owned records; the destination owner must verify committed
effects before issuing them. They do not replace destination read-back.

Changing this processing version invalidates old validation bundles; rebuild
and qualify the exact source/feed plan before deployment.

## Commands and shared skill

```bash
bezalel change-journal status --source <source> --feed <feed>
bezalel change-journal events --run-id <root> --limit 100
bezalel change-journal verify <receipt.json>
bezalel change-journal recover bookkeeping <root> --limit 100
```

The [owner-controlled recovery path](SKILL.md#recover-delivery) replays
Bookkeeping's committed control intent only. Exit 3 means a pending delivery
or a delivery error; inspect both fields before reporting verified delivery.
Configured Rules submission supports an exact `--feed` binding. Install the
shared source/feed skill with `bash skills/link.sh change-journal` (or a
temporary `--home` for installation tests). Both runtimes use one skill file.

Producer workflow qualification in `bezalel plan workflow`
reads back the actual completed validation root, exact frozen
submission, verified work counts, checks, zero delivery backlog and journal
receipts. An edited validation report cannot replace that authority. When
deploying to different stores, retain the validation databases and select their
read-only control and journal connections through the central connection section.
Otherwise the validation root must exist in the selected target stores.

## Run marker

A run's submission is marked `change-journal-v1`, and Bookkeeping refuses a run without the mark. Feed promotion uses the
[authorized AWS application workflow](../aws-snowflake-operations/SKILL.md): qualify counts, authorization, durable
receipts, completeness, destination parity, backlog and recovery for the intended feeds.

## Examples

- Acquisition: the Company target carries no capture step; capture belongs to
  the configured capture worker (L8). The Company route, from a raw capture, is
  in `docs/company-only-acquisition.md`.
- Ungated provider transport refused by the marker: SEC transport.
