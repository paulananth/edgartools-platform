# bookkeeping: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 23, 46
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 5 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a verified step, a worker failure, a restart and a target configured with run grain.

Required observable proof: exercise configured run-grain execution, fail a step, resume only unfinished work and reject unverified completion evidence. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-onboarding: Specify generic verification](./23-data-onboarding-generic-verification.md); [bookkeeping: Make progress resumable](./46-bookkeeping-resume.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator approved S1–S3: “approve all three go ahead”. (2026-12-10 19:55 ET)
- [x] Exercise configured run-grain failure, same-run recovery and incomplete check evidence. The failed result stopped S1, S2 recovered the run, and S3 exposed a missing-check gap instead of a PASS. (2026-12-10 19:55 ET)
- [x] Record stored outcomes, affected checks and limitations. Verified exact fixture keys and processed-file identities and observed empty unit, lease and checkpoint listings by run. (2026-12-10 19:55 ET)
- [x] File the separate [run-grain check coverage gap](gap-bookkeeping-run-check-coverage.md). Verified the omitted-result case reproduced it on a fresh disposable run. (2026-12-10 19:55 ET)
- [x] Publish the scoped change and evidence in [Verify Bookkeeping recovery and record the run-grain check gap](https://github.com/paulananth/edgartools-platform/pull/2576). Two disposable fixture cases, 80 scoped Hatchet checks, 199 documentation checks, and local link validation ran. (2026-12-10 19:56 ET)
- [x] Learning → skill: [Verify or continue](../../../skills/bookkeeping/RUN.md#verify-or-continue) requires explicit check coverage and distinguishes reused extracts from repeated worker checks, verified by the failed-result, resume and omitted-result cases. (2026-12-10 19:55 ET)

## Approved scenarios

Use disposable local PostgreSQL 16, the existing
[invented Form 4 capture builder](../../../tests/integration/test_ownership_target_postgres.py),
and the declared `sec.ownership/silver` run-grain target, with its real workers,
registered Silver specs, required reference pin and Journal step. Submit the
normal frozen Rules and manifest. Use one worker for the controlled fault at a
worker check boundary; do not replace the source reader, landings or Journal
with fakes. The installed Bookkeeping entrypoint differs from `03411df95`;
use the repository checkout for the proof.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — A write without a passing check cannot complete | Two invented filings, a frozen run, and no rows or Journal receipts for the fixture | Execute the target. After `land_owner` succeeds and `land_nd_transaction` writes, have the test harness return a failed required check for that transaction landing | Read back the extract identity, exact owner and transaction keys, and the failed check. The run stays open under the same ID, has no unit claims or checkpoints, and has neither later holding rows nor processed-file receipts. A durable write alone does not prove completion. |
| S2 — Resume the same frozen run | The retained artifacts, matching pins and stopped run from S1 | Remove only the injected failure and resume the same run with the real checks | Reuse the completed extraction, reconcile landing effects without duplicate keys, finish the remaining work, and verify the final Silver keys and exact processed-file identities. Read back one complete run, with no new run or per-unit control evidence. |
| S3 — Missing evidence is not a passing check | An isolated run at the same grain with a destination effect written | Withhold one required result from the real worker's check response at the same boundary | Expect refusal and no processed-file receipt. If the engine accepts the incomplete check response, record the observed gap and link a separate capability-gap ticket; do not change runtime behavior or grant a false PASS here. |

Run-grain recovery starts at the first declared step; it is not a restart at a
stored unit cursor. Prove that completed extraction is not rerun and that
destination effects are not duplicated. Distinguish those observations from
any worker re-entry or checking during recovery. Reuse the existing
[unit admission cases](../../../tests/integration/test_configured_bookkeeping_postgres.py)
only as a separate grain comparison, not as run-grain evidence.

Approval covers the stated disposable proof and its test-only fault injection.
No provider access, shared-store changes, Rules activation or hosted work is in scope.

## Answer

The disposable proof used the [Ownership capture builder](../../../tests/integration/test_ownership_target_postgres.py),
the normal prepared manifest and Rules submission, and the production
[run-grain driver](../../../edgar_warehouse/rules/local.py). It registered
both declared Silver tables and used the checked-in reference pin. The
test-only fault changed one returned check after the real worker had written
and read back its output. No runtime, Rules or permanent test code changed.

| Scenario | Observed control and stored evidence |
| --- | --- |
| S1 — Explicit failure | `land_nd_transaction` reported `silver.landed: false`. The same run stayed open with 2 reporting-owner rows, 2 transaction rows, no holding rows and no processed-file receipts. It had no per-unit rows, leases or checkpoints. |
| S2 — Same-run recovery | With the real check response restored, the original run completed without a replacement run. The source reader was not re-entered and the one saved extract retained its SHA-256. Exact Silver key readback found 2 owners, 2 transactions and 2 holdings; the Journal matched both file keys, content hashes and processing identities. This proves extraction reuse and no duplicate stored effects, not that all previously reached worker checks were skipped. |
| S3 — Omitted result: capability gap | On a separate run, the harness removed `silver.landed` while leaving the worker's other returned result intact. The run completed and the Journal accepted both processed-file receipts. This is **not** a PASS for incomplete check rejection. See [Require complete worker checks at run grain](gap-bookkeeping-run-check-coverage.md). |

Local Hatchet ran both fixture cases in 7.74 s; the second case asserts the
observed gap, not correct refusal. This is scoped, single-worker PostgreSQL 16
evidence for one configured target; it does not qualify other targets, hosted
execution or concurrent recovery.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
