# data-operations: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 22, 46, 52, 57
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 4 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record store generation, run and capture references, rules version, verified row counts and the next unfinished operation. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: bookkeeping and change-journal for recovery; catalog publication follows verified outcomes.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-onboarding: Make progress resumable](./22-data-onboarding-resume.md); [bookkeeping: Make progress resumable](./46-bookkeeping-resume.md); [change-journal: Make progress resumable](./52-change-journal-resume.md); [data-operations: Make the entrypoint executable](./57-data-operations-entrypoint.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify reuse, invalidation and blockers for the store generation, run and capture references, Rules version, stored counts and next action in [Resume from the source log](../../../skills/data-operations/OPERATIONALIZE.md#resume-from-the-source-log). Verified against the shared record and loader state contract. (2026-12-11 16:50 ET)
- [x] Walk a staged stop after the Silver run but before independent readback. Identify the first unfinished action in [Staged interruption](#staged-interruption). (2026-12-11 16:50 ET)
- [x] Compare unchanged evidence with a different store generation or intended input. Verify the distinction against retained Ownership replay and the scheduler and manifest cases below. (2026-12-11 16:50 ET)
- [x] Publish the resume guidance in [Resume Data Operations from the shared source log](https://github.com/paulananth/edgartools-platform/pull/2601). Twenty focused Hatchet checks, 199 documentation checks and 12 affected link checks passed. (2026-12-11 16:51 ET)
- [x] Learning → skill: [Resume from the source log](../../../skills/data-operations/OPERATIONALIZE.md#resume-from-the-source-log) binds stored-result claims to the store generation and run evidence, not the run label or connection alone. Verified by the generation and retained replay cases. (2026-12-11 16:50 ET)

## Answer

Use the [shared Resume record](../../../skills/data-platform/RESUME.md#the-record)
and its [Data Operations evidence](../../../skills/data-operations/OPERATIONALIZE.md#resume-from-the-source-log).
Use each store's own evidence for current state and keep references to the load
accounting, frozen run, receipts and independent readback. The repository
baseline is `32ad83f50`; the installed entrypoint differs and was not changed.

## Staged interruption

Place the stop in the [retained local Ownership proof](23-data-onboarding-generic-verification.md#answer)
after both targets finish and MDM is reconciled, before independent Silver
readback. The `Source` field links the same two receipted filings, Rules and
reference pin. `Phase` points to the two original run records, the verified
MDM result (two owner records bound to one Person and one director link)
and the Silver run and receipt evidence. Do not mark Silver readback or
unchanged replay verified at this point. The staged record assumes a matching
disposable store generation; the retained proof does not publish a scheduler
marker, and its disposable volume was removed.

| Evidence at handoff | First unfinished action |
| --- | --- |
| Store generation, inputs and frozen runs match | Data Operations independently reads the Silver owner, transaction and holding keys and link endpoints for the two filings, comparing against the bounded scope. Do not repeat MDM reconciliation or the completed writes. The original proof later read two rows of each kind and eight matching link endpoints, then replayed without force and saw zero new runs, both files skipped per target, and unchanged rows. |
| Store generation differs at the same address | Recheck destination readiness before accepting any stored-result claim. Keep the old results as evidence for the old generation. The [scheduler generation case](../../../tests/unit/test_load_jobs.py#L718-L733) retains the old state file but does not use its completed lines on a reset store. |
| Intended capture or Rules version differs | Reopen dependent selection and result verification for the new scope, without changing the original pins. The [manifest cases](../../../tests/mdm/test_company_facts_silver_target.py) select no work unchanged, one file after its bytes change, and both under a changed Rules identity. |
| Original generation or required evidence cannot be verified | Block the affected readback or recovery; route missing capture evidence to its producer, frozen execution evidence to Bookkeeping, and pending delivery to its outbox owner. Keep downstream publication unchecked. |

This is a walkthrough using retained proof and existing behavior checks,
not a new load, crash, shared-store readback or catalog publication.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
