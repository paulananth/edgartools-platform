# bookkeeping: Define one responsibility

Type: task
Status: resolved
Priority: P1
Blocked by: 01, 19
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 1 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Own run plans, execution state, worker verification and recovery; source interpretation belongs to configured readers.

Inventory existing instructions against the neighboring owners: data-operations operates the run; change-journal owns delivery receipts. Reconcile the current index and references before moving any text.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-onboarding: Define one responsibility](./19-data-onboarding-responsibility.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record owned decisions, inputs and outputs in [Bookkeeping's owner table](../../../skills/bookkeeping/SKILL.md#decisions-artifacts-and-handoffs), checked against the control specification. (2026-12-09 21:21 ET)
- [x] Assign configuration, control, worker verification, delivery and operational recovery to their owners; record both ends of the handoffs in the [shared ownership index](../../../skills/data-platform/OWNERSHIP.md#the-contract). (2026-12-09 21:21 ET)
- [x] Trace a verified step, worker failure, restart and configured run-grain target in [Retained evidence](#retained-evidence). Reuse the linked disposable coverage rather than running a new load. (2026-12-09 21:21 ET)
- [x] Publish the guidance in [PR #2539](https://github.com/paulananth/edgartools-platform/pull/2539). Link validation, 198 genericity/skill-text checks and 58 ownership/bundle/control-contract checks passed. (2026-12-09 21:22 ET)
- [x] Learning → skill: [Decisions, artifacts and handoffs](../../../skills/bookkeeping/SKILL.md#decisions-artifacts-and-handoffs) distinguishes worker verification, Bookkeeping admission and durable Journal receipt; [Grain](../../../skills/bookkeeping/SKILL.md#grain-how-much-bookkeeping-a-target-uses) states what survives when there are no unit records. Verified against both retained execution paths. (2026-12-09 21:21 ET)

## Answer

Bookkeeping owns the execution plan and run control, including the worklist,
dependency readiness, leases and checkpoints where the target has them,
evidence admission, and its own control-event delivery intent. It consumes the
declared target and grain, the frozen Rules and bounded input references, and
worker reports and delivery acknowledgements. It supplies the execution
configuration, control state, admitted evidence and the information Data
Operations needs to resume the run.

Data Onboarding defines new-source readers, Dataset Contracts and target
intent; Refining Rules owns live rule changes and Data Quality owns the checks'
meaning. The Rules runner freezes the configured submission. Workers own
effects, their reconciliation and destination readback. The Change Journal
owns durable event and receipt evidence; each producer owns its outbox.
Data Operations drives and recovers the configured load using those contracts.
The skill's owner table and the shared index name what travels at each handoff.
The [skills index](../../../skills/README.md#stages-12-ingestion-storage-cleaning-and-modeling)
already routes these skills; the procedures remain with their owners.

The baseline is `11ec85190` on `origin/main`, with blockers 01 and 19 resolved.
The installed Bookkeeping alias points to the main checkout and its entrypoint
matched the baseline. No installed copy or implementation was changed.

## Retained evidence

| Case | Evidence and owner boundary |
|---|---|
| Verified step | The [two-worker control case](../../../tests/integration/test_configured_bookkeeping_postgres.py#L868-L920) submits a frozen manifest through Rules, executes copy and count in separate worker processes and finalizes four verified units. The worker's output and runtime evidence are distinct from Bookkeeping admission. |
| Worker failure | The [failed attempt case](../../../tests/integration/test_configured_bookkeeping_postgres.py#L233-L249) records the worker's failure, exposes its step without the private error text, and starts a second attempt. Failure is not verified completion; Operations can diagnose from the status and bounded logs. |
| Restart after a write | In the [destination-before-report case](../../../tests/integration/test_configured_bookkeeping_postgres.py#L545-L557), an expired claim is resumed on the same run, and the replacement worker verifies the retained output without rewriting it. [Pending Journal delivery](../../../tests/integration/test_configured_bookkeeping_postgres.py#L560-L582) is separate: a verified run can wait until its control event is durably delivered. |
| Configured run grain | The [run-grain control test](../../../tests/storage_adapters/test_bookkeeping_runtime.py#L485-L541) shows a run with no unit counts or items, an external runner that checks its steps, and a failed check leaving the run open. The [retained Ownership load](23-data-onboarding-generic-verification.md#answer) ran the configured `mastering` and `silver` targets ([both declare run grain](../../../sources/sec.ownership/source.yaml#L27-L42)); each completed after processing two files, and the unchanged replay skipped both per target. This is not unit admission or a live recovery of those particular targets. |

These are retained control tests and one prior disposable source proof, not a
new runtime qualification, provider request, deployment or store operation.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
