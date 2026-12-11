# change-journal: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 46, 51
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 4 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record producer identity, event range, delivery receipts, retry state and applicable processing fingerprints. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-operations reports completion; producer and bookkeeping owners recover their own execution.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [bookkeeping: Make progress resumable](./46-bookkeeping-resume.md); [change-journal: Make the entrypoint executable](./51-change-journal-entrypoint.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions in [Resume from the source log](../../../skills/change-journal/SPEC.md#resume-from-the-source-log), verified against the shared record and the producer authority boundary. (2026-12-11 07:37 ET)
- [x] Resume a staged interruption from recorded artifacts and name the first unfinished action. The [lost-acknowledgment walkthrough](#staged-interruption) selects Bookkeeping's exact committed delivery, not a re-execution. (2026-12-11 07:37 ET)
- [x] Show unchanged work is reused and changed inputs cannot reuse stale proof. Verified the exact retry, conflicting receipt and changed processing cases under [Staged interruption](#staged-interruption). (2026-12-11 07:37 ET)
- [x] Publish the scoped change in [Resume Change Journal delivery from the shared source log](https://github.com/paulananth/edgartools-platform/pull/2589). Local Hatchet passed 10 focused checks, including lost acknowledgment, receipt conflicts and changed file selection; 199 documentation checks and 48 local links passed. (2026-12-11 07:38 ET)
- [x] Learning → skill: [Resume from the source log](../../../skills/change-journal/SPEC.md#resume-from-the-source-log) separates exact receipt existence from producer acknowledgment and binds the event range to expected keys, not a Journal inspection cursor. Verified against the stopped delivery and identity cases. (2026-12-11 07:37 ET)

## Answer

Use the existing [source Resume record](../../../skills/data-platform/RESUME.md#the-record).
Link the exact producer intent, expected event membership, receipts and
fingerprints; keep authoritative retry state in the producer outbox.
The audit uses repository baseline `1197388ea`; the installed entrypoint
differs and was not changed.

## Staged interruption

Use [`test_outbox_atomic_with_progress_and_lost_delivery_ack`](../../../tests/integration/test_configured_bookkeeping_postgres.py).
Stage the handoff after the committed Bookkeeping event reaches the Journal
but before Bookkeeping records its acknowledgment. The fixture records a
`waiting` run, one committed event and one pending acknowledgment. In the
common log, `Phase` points to that root, the producer's one expected event
and its retained Journal receipt. `Connection names` identifies the
original disposable control destination by duty. `Next action` remains
unchecked: **Bookkeeping recovers that committed delivery**, using the
ordinary [bounded recovery command](../../../skills/change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery).
The fixture exercises the underlying delivery and finalization interfaces.
No processed-file fingerprint belongs to this control event.

| Resume evidence | First unfinished action |
| --- | --- |
| Exact committed envelope and receipt match; acknowledgment is pending | Bookkeeping replays the same event. The Journal returns the original receipt, and Bookkeeping acknowledges one delivery. Then Data Operations verifies the same run's completion; no worker needs to execute again. |
| Exact receipt is already acknowledged | Reuse the evidence and hand off any remaining run verification; do not redeliver. |
| Original intent, destination or required receipt cannot be verified; conflicting content under the same key | Keep acknowledgment unchecked and route the blocker to the producer or store owner. The [exact-receipt case](../../../tests/integration/test_change_journal_postgres.py) rejects changed content under the original key and a damaged receipt; neither can turn that pending intent green. |
| A different delivery changes a file's content hash, or changed configuration changes its processing identity | Reopen only the dependent match and handoff. The [configured manifest cases](../../../tests/mdm/test_company_facts_silver_target.py) select no files for unchanged inputs, only the changed file for different bytes, and both files under a changed Rules identity. Those are loader selection results, not a new run or permission to process it. |

The cases verify delivery and loader selection at their own boundaries.
The staged log walkthrough adds no runtime or scenario code and claims
no new source load, provider access or deployed recovery.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
