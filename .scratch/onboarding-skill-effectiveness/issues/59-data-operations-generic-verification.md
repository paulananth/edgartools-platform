# data-operations: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 23, 47, 53, 58
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 5 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a first local load, unchanged replay, a missing capture receipt and a recoverable failed step.

Required observable proof: load into disposable PostgreSQL through the supported command, reconcile every input disposition and verify a no-op replay without stale-store false positives. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-onboarding: Specify generic verification](./23-data-onboarding-generic-verification.md); [bookkeeping: Specify generic verification](./47-bookkeeping-generic-verification.md); [change-journal: Specify generic verification](./53-change-journal-generic-verification.md); [data-operations: Make progress resumable](./58-data-operations-resume.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios before test implementation. The operator approved all four: “approve all four go ahead”. (2026-12-11 19:34 ET)
- [x] Use the existing generic path to load into disposable PostgreSQL through the supported command, reconcile every input disposition and verify a no-op replay without stale-store false positives. All four approved scenarios passed through the local Hatchet proof; see [Answer](#answer). (2026-12-11 19:44 ET)
- [x] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof. The CLI results were checked against independent destination and Journal readback. (2026-12-11 19:44 ET)
- [x] Publish the scoped change and evidence in [Verify generic Data Operations acceptance on disposable PostgreSQL](https://github.com/paulananth/edgartools-platform/pull/2610). All 209 affected checks passed and the local documentation links resolved. (2026-12-11 19:45 ET)
- [x] Learning → skill: [Accept an onboarded source](../../../skills/data-operations/OPERATIONALIZE.md#accept-an-onboarded-source) separates zero-work replay from same-run recovery, and treats a missing receipt manifest as a capture-owner blocker. Verified by S2–S4. (2026-12-11 19:44 ET)

## Approved scenarios

Use the existing [disposable store bootstrap](../../../infra/scripts/local-test-stores.py),
[invented Form 4 fixtures](../../../tests/integration/test_ownership_target_postgres.py)
and [configured loader](../../../edgar_warehouse/rules/loading.py). Exercise
the declared Ownership `mastering` and `silver` targets through
`edgar-warehouse load`, not a test-only worker pipeline. Seed only the
invented issuer prerequisite and use the checked-in reference pin and
registered Silver specs. The repository baseline is `f14d5e9a1`; the
installed Data Operations entrypoint differs and is not under test.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — First local load | Two invented Form 4 filings, verified capture receipts, an empty fixture scope, and disposable PostgreSQL 16 | Run the supported loader for each declared target with its configured grain and explicit capture and store references | Account for both files per target as processed, skipped or refused; expect two processed, no skips or refusals, and one complete run per target. Independently reconcile two MDM owner records to one Person and one director link; verify two Silver owners, two transactions, two holdings, eight resolved link endpoints, and the exact required processed-file matches. |
| S2 — Unchanged replay and stale-state control | The S1 runs, exact destination readback and receipts tied to the original store generation | Repeat both commands without force; separately present a completed scheduler state file to a different disposable database generation on the same PostgreSQL instance, reusing the label | On the original generation, select zero new files, skip both per target, create no new run, and preserve exact stored rows, bindings and receipts. The scheduler sets the stale state file aside and its `done` lines satisfy no waits on the new generation. This negative control checks the state gate; it does not require a third load. |
| S3 — Missing capture receipt manifest | A separate fixture folder with the invented source bytes but no `receipts.jsonl` | Invoke the normal loader for the Silver target without reconstructing the receipts | Stop with a missing-receipt error. No run is submitted for that delivery and no fixture destination row or processed-file receipt is written. Do not claim a ready or empty delivery; send the blocker to the capture owner. |
| S4 — Recoverable landing failure | A separate receipted fixture and ready disposable stores, with a test-only PostgreSQL constraint that refuses the later holding landing but allows the earlier landings | Invoke the same loader, restore the disposable table by removing only the injected constraint, then repeat the same command without force | Initially, the run remains unfinished, earlier effects read back, holding rows and Silver processed-file receipts are absent. The repeat finishes the same frozen run, selects no replacement work, preserves the saved extraction and reconciles exact Silver keys and Journal matches. Report any worker re-entry separately from duplicate stored effects. |

The temporary failure injection is confined to a disposable table. No
provider request, shared-store changes, Rules activation or hosted work
is in scope. If the existing path cannot prove an approved behavior, record
the observed gap separately rather than changing runtime code or marking it
passed. The retained local and recovery proofs are supporting evidence, not
a substitute for running these approved scenarios.

## Answer

Qualify the declared targets through `edgar-warehouse load`, using the
published reference pin and exact Silver specs, then reconcile stored outcomes
independently. The bounded Hatchet proof ran against `5345b04d7` on an
isolated PostgreSQL 16 instance with one invented issuer prerequisite. There
were no provider requests, shared-store writes, Rules activation or hosted
actions.

| Scenario | Observed proof |
| --- | --- |
| S1 — First load | Both targets used run grain. Each processed 2 files, skipped or refused 0, and completed 1 run. MDM readback matched 2 owner records to 1 Person and 1 director relationship to the seeded Company. Silver matched 2 owners, 2 transactions, 2 holdings, the pinned transaction-code label and 8 resolved endpoints. Change Journal readback matched 4 processed-file receipts by run, target processing identity, file key and content hash. |
| S2 — Unchanged replay | Each target processed 0 files, skipped 2 and submitted 0 runs. Six stored table snapshots, the run listing and Journal receipts were unchanged. A different database on the same instance produced a different generation; the scheduler preserved the old state byte-for-byte and trusted neither completed line for the reused label. No load ran on that second generation. |
| S3 — Missing receipt manifest | The loader returned nonzero and identified `receipts.jsonl`. No new run, fixture destination row or processed-file receipt was written. That evidence does not assert that no Dataset Contract registration was attempted. The capture owner must supply a receipted delivery. |
| S4 — Recoverable landing failure | A disposable holding constraint left the run `running` with 2 owners, 2 transactions, 0 holdings and 0 processed-file receipts for the failed delivery. Removing only the constraint and repeating the same command without force completed the original frozen run and created 0 replacement runs. Earlier row images were unchanged; 2 holdings and 2 exact file receipts landed. The source-read artifact held both filings' extracted rows inline and its hash and modification time were unchanged. Earlier landing receipts were unchanged; that does not show how many worker checks re-entered. |

This proves one bounded fixture and the generation gate, not other targets
or grain, provider coverage, hosted readiness, or new reference publication.
The disposable container and volume were removed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
