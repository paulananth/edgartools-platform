# change-journal: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 47, 52
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 5 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: the same event delivered twice, changed processing identity and a delivery failure after a durable producer commit.

Required observable proof: assert duplicate delivery is harmless, changed processing identity is handled correctly and a delivery retry does not rerun a completed source load. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [bookkeeping: Specify generic verification](./47-bookkeeping-generic-verification.md); [change-journal: Make progress resumable](./52-change-journal-resume.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios before test implementation. The operator approved all three: “approve all three go ahead”. (2026-12-11 11:13 ET)
- [x] Exercise the existing generic path for duplicate delivery, changed processing identity and a committed-work delivery retry. All three disposable PostgreSQL cases passed through local Hatchet. (2026-12-11 11:16 ET)
- [x] Record exact receipts, selected file keys, control attempts and destination row versions with limitations under [Answer](#answer). Verified by independent store readback, not worker call counts alone. (2026-12-11 11:16 ET)
- [x] Publish the proof in [Prove Change Journal retry, file selection and delivery-only recovery](https://github.com/paulananth/edgartools-platform/pull/2591). Three disposable cases and 10 scoped checks passed through Hatchet, along with 199 documentation checks and 48 local links. (2026-12-11 11:18 ET)
- [x] Learning → skill: [Prove retry and selection](../../../skills/change-journal/SPEC.md#prove-retry-and-selection) compares exact durable receipts, selected keys and the producer's stored outcomes separately, verified by S1–S3. (2026-12-11 11:16 ET)

## Approved scenarios

Use disposable local PostgreSQL 16, the restricted runtime duties and the
existing Journal, manifest and Ownership fixtures. Use invented inputs only.
The installed Change Journal entrypoint differs from repository baseline
`5cdf00bc8`; use the repository version. No production code, source Rules,
shared store, provider request or hosted operation is in scope.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Same event delivered twice | One valid invented envelope and an empty Journal scope | Append the envelope twice through the same restricted role, verify its receipt, then attempt the same producer/key with different content | Exactly one durable event remains. Both identical appends return the same receipt ID, canonical hash, envelope and recording time. The conflict is refused and the first receipt still verifies. |
| S2 — New processing identity | Two receipted invented files and their original processed-file events in the real Journal, using the existing [configured manifest fixture](../../../tests/mdm/test_company_facts_silver_target.py) | Prepare the identical delivery, then prepare it again with only the processing identity changed through a test-only Rules input; do not force or activate a version | Unchanged inputs select zero files and produce no manifest. The changed identity selects the exact two file keys under the new identity; both old events remain intact and neither new key is already recorded. This proves selection, not a new source load. |
| S3 — Delivery failure after source work commits | The [Ownership Silver fixture](../../../tests/integration/test_ownership_target_postgres.py) with its test-only unit-grain Bookkeeping target, real source and Silver workers, verified Silver rows and committed control outbox | Interrupt the Journal append after producer commit. Read pending state and stored rows, restore availability, and invoke only `change-journal recover bookkeeping` for the same run | While blocked, intent stays pending and the source effects remain durable. Recovery delivers the exact committed keys and lets Bookkeeping acknowledge them; the run can then be finalized separately. Compare exact Silver keys and row versions, run IDs and verified attempts before and after; no worker or replacement run repeats the source load. |

S3 proves Bookkeeping's unit-grain control-outbox path. The source work is
finished before recovery, but the control run can still be waiting on delivery.
It does not treat a run-grain file event as a Bookkeeping outbox event or
promise that a run-grain restart skips destination worker checks. Use the
retained [run-grain evidence](47-bookkeeping-generic-verification.md#answer)
only for that distinct path. If an approved behavior has no existing generic
path, record a separate capability gap and do not claim it passed.

## Answer

All three approved cases ran in local Hatchet on disposable PostgreSQL 16
using existing fixtures and restricted runtime roles. The proof ran three
cases in 10.40 seconds. The only injected changes were the fixture Rules
input for S2 and an append failure for Bookkeeping's events in S3.

| Scenario | Observed stored evidence |
| --- | --- |
| S1 — Exact duplicate | Two identical appends returned one receipt with the same ID, canonical hash, envelope and recording time. Conflicting content under the same producer/key was refused, and the original was the only row in the root and still verified. |
| S2 — Changed identity | The real Journal worker recorded and verified two fixture file events. With unchanged capture and Rules, the manifest builder selected zero files and returned no manifest. Changing only the test Rules identity selected the same two file keys and content hashes under a different processing identity. Both old receipts still verified unchanged; neither new key was recorded. |
| S3 — Delivery-only recovery | Real read, Silver landing and processed-file workers completed in a test-only unit-grain configuration. The blocked append left seven verified units, seven pending Bookkeeping intents, and two durable processed-file receipts. `change-journal recover bookkeeping` delivered the seven original envelopes and cleared the pending intent; finalization was separate. Exact keys and PostgreSQL MVCC row versions for two owners and four position rows, both processed-file receipts, all verified attempts and the run set were unchanged. No worker was re-entered. |

The [Company Facts fixture](../../../tests/mdm/test_company_facts_silver_target.py)
supplies S2's manifest inputs, not evidence of a Company Facts load. S3 uses
the [Ownership fixture](../../../tests/integration/test_ownership_target_postgres.py)
with the [existing protocol harness](../../../tests/support/bookkeeping_protocol.py)
and the real warehouse recovery command. The proof establishes delivery-only
recovery for that test's unit-grain outbox; it does not qualify run-grain
restart, other engines, standalone-wheel installation or hosted recovery.
No runtime, source Rules or permanent test code changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
