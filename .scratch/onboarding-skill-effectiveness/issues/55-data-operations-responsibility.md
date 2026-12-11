# data-operations: Define one responsibility

Type: task
Status: resolved
Priority: P1
Blocked by: 01, 19, 43, 49
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 1 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Establish live readiness, operate supported loads and independently verify stored results and recovery.

Inventory existing instructions against the neighboring owners: bookkeeping and change-journal for recovery; catalog publication follows verified outcomes. Reconcile the current index and references before moving any text.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-onboarding: Define one responsibility](./19-data-onboarding-responsibility.md); [bookkeeping: Define one responsibility](./43-bookkeeping-responsibility.md); [change-journal: Define one responsibility](./49-change-journal-responsibility.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List readiness, load and recovery decisions, inputs and outputs in [Decisions, artifacts and handoffs](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs). Verified against the configured loader, recurring loop and retained local proof. (2026-12-11 12:44 ET)
- [x] Assign source configuration, store setup, load jobs and control, receipt recovery, worker checks and catalog publication to their owners. Verified the reciprocal [shared index](../../../skills/data-platform/OWNERSHIP.md#the-contract) and the owning guides. (2026-12-11 12:44 ET)
- [x] Trace first load, unchanged replay, unreadable capture receipt and recoverable failed step under [Retained traces](#retained-traces), without repeating a load or treating readback as approval. (2026-12-11 12:44 ET)
- [x] Publish the change in [Define Data Operations ownership of readiness, loads and reconciliation](https://github.com/paulananth/edgartools-platform/pull/2594). Passed 17 scoped Hatchet checks, 199 documentation checks and 40 affected link checks. The initial broader check selection timed out locally. (2026-12-11 12:48 ET)
- [x] Learning → skill: the [operational handoff](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs) requires independent stored-result reconciliation and uses grain-specific control and receipt evidence. The retained first load and recovery distinguish these from catalog status and delivery alone. (2026-12-11 12:44 ET)

## Answer

Data Operations owns the readiness verdict for the selected environment,
operates the authorized configured load, and independently reconciles its
stored result or recovery. The [configured loader](../../../edgar_warehouse/rules/loading.py)
checks registered Silver specs, resolves resumable work and submits the bounded
delivery. The runbook records its verdict, evidence and next owning action.
Data Onboarding owns new configuration and first-time Silver tables, Data
Platform owns shared DDL, and Bookkeeping owns load-job and control contracts.
The Journal verifies durable receipts; the producer owns its outbox. The
[shared index](../../../skills/data-platform/OWNERSHIP.md#the-contract) records
the distinct handoff of actual run state and verified quality evidence to
OpenMetadata, which owns post-load publication and readback.

The installed Data Operations entrypoint matched repository baseline
`1985f760e`. This ticket edits the repository bundle only.

## Retained traces

| Case | Operations decision and owning handoff |
| --- | --- |
| First local load | The [Ownership proof](23-data-onboarding-generic-verification.md#answer) accepted two invented receipted filings, their reference pin and registered Silver specs in disposable PostgreSQL 16. The configured loader completed one run per target; separate reads matched exact MDM/Silver keys and all eight Silver link endpoints. This qualifies the bounded local target, not a hosted deployment. |
| Unchanged replay | The same proof selected zero files, skipped both filings per target and started no run. Ordered stored rows were unchanged. Operations reports that comparison; the loader uses the Journal's exact matches, not a receipt count as proof of business completion. |
| Missing capture receipt | The [receipt reader](../../../edgar_warehouse/mdm/raw_capture.py) requires `receipts.jsonl`, and the [scheduler test](../../../tests/unit/test_load_jobs.py#L806-L810) classifies a missing or unreadable file as a blocker on the first attempt. Hold the affected target, hand the receipt gap to the capture owner and continue only independent ready work. This case checks error classification, not acquisition or a real missing-delivery run. |
| Recoverable failed step | The [run-grain proof](47-bookkeeping-generic-verification.md#answer) kept a failed Silver check open, then continued the same frozen run after the fault cleared, reusing its extract and reconciling its stored keys and two processed-file events. Operations owns the recovery and verdict; Bookkeeping supplies the grain-specific control and workers supply checks. A [unit-grain outbox retry](53-change-journal-generic-verification.md#answer) is separate: its owner acknowledges committed delivery without starting workers, and Operations verifies completion afterward. |

These are traces of retained, scoped evidence. No provider request, new load,
activation, catalog publication or hosted operation was performed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
