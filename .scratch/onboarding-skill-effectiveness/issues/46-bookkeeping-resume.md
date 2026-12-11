# bookkeeping: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 22, 45
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 4 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record run identity, pinned inputs, verified versus unfinished steps, checkpoints and failure reason. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-operations operates the run; change-journal owns delivery receipts.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-onboarding: Make progress resumable](./22-data-onboarding-resume.md); [bookkeeping: Make the entrypoint executable](./45-bookkeeping-entrypoint.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for run identity, pinned inputs, verified versus unfinished steps, checkpoints and failure reason. Verified against the shared Resume record and the Bookkeeping recovery procedure. (2026-12-10 18:44 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The outage fixture retained one pending delivery; replayed its delivery and finalized the same run in disposable PostgreSQL 16. (2026-12-10 18:44 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Verified the missing/corrupt manifest refusals, exact delivery replay, and retained run-grain skip evidence. (2026-12-10 18:44 ET)
- [x] Publish the guidance and evidence in [Resume Bookkeeping from the shared source log](https://github.com/paulananth/edgartools-platform/pull/2572). Focused Hatchet and documentation checks and local link validation passed. (2026-12-10 18:46 ET)
- [x] Learning → skill: [Resume from the source log](../../../skills/bookkeeping/RECOVERY.md#resume-from-the-source-log) keeps the run's identity and next action in the log and its checkpoints with their owner. Verified by the staged delivery handoff and checkpoint comparison test. (2026-12-10 18:44 ET)

## Answer

Use the [shared source Resume record](../../../skills/data-platform/RESUME.md#the-record)
and the [Bookkeeping resume procedure](../../../skills/bookkeeping/RECOVERY.md#resume-from-the-source-log).
Record the target and grain, the validated plan and pinned input references,
the run ID, and the next action with its owner and failure reason. Read
checkpoints and admitted reports from Bookkeeping at unit grain, not from a
copy in the source log. At run grain, use loader progress, worker readback and
Journal receipts instead. The installed Bookkeeping entrypoint differed from
the repository baseline `c78254010`; the walkthrough uses the repository text.

## Staged interruption

Use the invented `artifact.copy` fixture in
[`test_journal_failure_and_recovery`](../../../tests/integration/test_configured_bookkeeping_postgres.py).
Stage the handoff at the test's outage boundary: the worker's output/check
was admitted and Bookkeeping has one pending delivery. Its run is `waiting`,
not complete. The plan and manifest belong to that same fixture run. The
source log refers to the fixture's generated run ID, with a sanitized
`Journal unavailable` failure, and does not duplicate its unit or checkpoint.

| Evidence at resumption | First unfinished action and disposition |
| --- | --- |
| Frozen references match; the Journal is available again | Recover the one committed Bookkeeping delivery under the [Change Journal procedure](../../../skills/change-journal/SKILL.md#recover-delivery). Keep the admitted worker result; no worker runs again. Data Operations verifies completion after acknowledgement. The test exercises delivery and finalization through the control API, not the CLI wrapper. |
| A different input manifest is intended | Reopen dependent Bookkeeping validation for the proposed input before authorizing any new run. The old run and its result still describe its own frozen scope; a new manifest cannot borrow that result. |
| The original frozen manifest is missing or has different bytes | Block continuation and ask the artifact owner to restore the exact bytes. Leave the delivery action unchecked. [`test_no_work_starts_on_a_changed_manifest`](../../../tests/integration/test_configured_bookkeeping_postgres.py) exercises both cases; it does not stage a second Journal outage. |

The lost-delivery-acknowledgement case in the same test file checks exact
delivery recovery after the Journal already has the envelope.
The separate [Data Onboarding replay evidence](./23-data-onboarding-generic-verification.md#answer)
shows that a completed run-grain delivery with matching processing identities
skipped both files per target and created no run. It is not a mid-run crash
test or evidence of unit checkpoints. The staged handoff exercises the
documentation against the local fixture; it makes no hosted recovery claim.

## Verification

Local Hatchet ran 89 existing tests, including the disposable PostgreSQL 16
Journal-outage, lost acknowledgement, missing/corrupt manifest and stale
checkpoint cases. The missing and corrupt manifest cases refused to start
work. The unchanged delivery finished the same run without redoing the
admitted work. Genericity and skill-citation checks passed (199); local links
and `git diff --check` passed. No new test or runtime code was added.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
