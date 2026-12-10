# change-journal: Define one responsibility

Type: task
Status: resolved
Priority: P1
Blocked by: 01, 43
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 1 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Own durable change events, receipts, skip identity and delivery recovery without taking ownership of source execution.

Inventory existing instructions against the neighboring owners: data-operations reports completion; producer and bookkeeping owners recover their own execution. Reconcile the current index and references before moving any text.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [bookkeeping: Define one responsibility](./43-bookkeeping-responsibility.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List canonical event, receipt and processed-file decisions and artifacts in the [Journal owner table](../../../skills/change-journal/SKILL.md#decisions-artifacts-and-handoffs); compare the standalone CLI, producer recovery and loader implementation. (2026-12-09 21:41 ET)
- [x] Assign processing identity, intent, destination proof and operational completion to their owners; reconcile the [shared index](../../../skills/data-platform/OWNERSHIP.md#the-contract) with the existing Bookkeeping and Operations handoffs. (2026-12-09 21:41 ET)
- [x] Trace identical event delivery, changed processing identity and failed delivery after control commits in [Retained evidence](#retained-evidence), without repeating the disposable work. (2026-12-09 21:41 ET)
- [x] Publish the scoped guidance in [PR #2541](https://github.com/paulananth/edgartools-platform/pull/2541). Link validation and 207 focused skill, ownership, bundle and independence checks passed. (2026-12-10 06:45 ET)
- [x] Learning → skill: the [Journal owner table](../../../skills/change-journal/SKILL.md#decisions-artifacts-and-handoffs) separates existence of a matching receipt from producer completion and treats changed work identity and delivery retry as different decisions. (2026-12-09 21:41 ET)

## Answer

Change Journal owns the immutable event and exact durable receipt, including
deduplication by producer and event key and processed-file lookup. It receives
bounded producer envelopes and evidence references; it returns the matching
receipt or a conflict. A Journal read does not inspect business data.

The [loader](../../../edgar_warehouse/mdm/changed_files.py#L25-L79) derives the
processing identity from the relevant configuration and shared inputs, then
selects unrecorded files. Source workers own completeness and destination
checks. Bookkeeping owns control state and its own delivery intent. Each
producer retries its original envelope and acknowledges it after verified
readback; the Journal cannot clear a producer's backlog. Data Operations
reports completion from both the run and destination evidence, not event
presence alone. The existing skill index already routes the owners.

Baseline `b5610e8a9` on `origin/main` contains prerequisites 01 and 43.
The installed Change Journal entrypoint matched the baseline. The repository
skill and its specification document the boundary; no installed copy,
application command or runtime code changed.

## Retained evidence

| Case | Observation and boundary |
|---|---|
| Same event twice | The [PostgreSQL append case](../../../tests/integration/test_change_journal_postgres.py#L36-L50) returns the original receipt for identical content, verifies exact readback and rejects a changed envelope or damaged receipt. This proves Journal behavior, not execution of the producer effect. |
| Changed processing identity | The [manifest identity test](../../../tests/mdm/test_read_units.py#L233-L238) changes a shared reading and observes a different identity. In the [retained N-PORT proof](../../onboarding/sec.nport.fund/onboarding-log.md#configured-local-proof), a changed identity selected the same archive again; identical replays selected zero files under that identity. The loader made the selection from recorded keys. The retained unresolved Fund links remain a separate destination-quality result. |
| Delivery fails after a durable producer commit | In the [Bookkeeping outbox cases](../../../tests/integration/test_configured_bookkeeping_postgres.py#L560-L582), verified work has a committed intent. A failed append leaves one pending delivery and the run waiting; a lost acknowledgement after append also leaves it waiting. The owner retries the committed event and completes after durable readback, without executing source work again. The [recovery command](../../../edgar_warehouse/application/journal_recovery.py#L8-L33) composes that delivery outside the Journal core. |

Retained tests and the disposable source log support these boundaries. This
ticket does not perform a source run, provider request, store write or deployment.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
