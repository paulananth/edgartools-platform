# data-quality: Measure effectiveness

Type: task
Status: resolved
Priority: P0
Blocked by: 06, 12, 18, 29
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-quality](../../../skills/data-quality/SKILL.md)
Step: 6 of 6
Skill dependencies: data-profiling, data-modeling
Applicability: Every source with field constraints, defects or downstream quality obligations.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: valid and invalid rows, a deferred identity and a failing check that must survive into stored quality evidence. Measure missed defects, false refusals, unaccounted invalid rows and repeated quality measurements. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/data-quality/SKILL.md: plan, measure, decide, write, Publish quality meaning to the business catalog. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-profiling: Measure effectiveness](./12-data-profiling-effectiveness.md); [data-modeling: Measure effectiveness](./18-data-modeling-effectiveness.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md)

Priority rationale: Measured checks and dispositions prevent unsafe mappings.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record the pinned baseline and acceptance targets in [Comparison protocol](#comparison-protocol) before running either arm. (2026-12-07 20:06 ET)
- [x] Run matching scenarios; both commands passed, with separate wall, fixture and worker-call timings and explicit proof limits in [Answer](#answer). (2026-12-07 20:08 ET)
- [x] Score the predeclared outcomes: both accounted for every record with no missed defect or false refusal; both missed the zero-repeat target. (2026-12-07 20:08 ET)
- [x] Publish the measured comparison and its scoped follow-up in [Measure configured quality workflow effectiveness](https://github.com/paulananth/edgartools-platform/pull/2499); both disposable PostgreSQL proofs passed. (2026-12-07 20:10 ET)
- [x] Learning → skill: no new skill rule. [Data Quality resume](../../../skills/data-quality/RESUME.md) governs reuse of measured evidence; stable admitted results do not prove the worker skipped evaluation. The measured runtime gap has its own ticket. (2026-12-07 20:08 ET)

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.

## Comparison protocol

- **Baseline:** `1084161a9706ffe37bd177418b02888a8600b002`, the parent of the Data Quality entrypoint merge; `SKILL.md` blob `6d74dcee86acc8c9293c9ceb66bf81ad5135b583`. **Revised:** `40ecb34e82b5e23f5933df90ca6974284f58fddc`; `SKILL.md` blob `d2666eb9c9e0043dbd840f622ad55f10bcab80c0`. Use the repository copies, not the installed skill.
- Use one matched command pair over the [approved S1–S4 fixture](./29-data-quality-generic-verification.md#proposed-scenarios-givenwhenthen): valid, flagged, and identity-deferred input, then a lost worker report and replay. Run each revision's existing integration test on its own disposable PostgreSQL 16 instance with the same local interpreter and dependencies. The test configures each revision's own supported registration and evidence path; the invented input and expected observable results do not change.
- Count missed defects against the one planted invalid value. Count false refusals among the two records eligible to stage. Count unaccounted input from staging/set-aside and from checked/unknown counts. Count repeated quality measurements by observing calls to the configured check evaluator inside the initial and replay worker calls, without changing the evaluator's behavior. Require a positive initial count for the replay measurement to be valid.
- **Targets:** no missed defect, false refusal, unaccounted row or repeat evaluation on replay; the admitted result must remain `unknown` with one failure and one identity-deferred row. Claim improvement only if an observed outcome improves without regression. A missing command, failed test, or unobserved evaluator is unavailable evidence, not zero.
- Record child-process wall time, test setup/call/teardown and the two worker calls separately. No operator or remote job wait is introduced; local times include scheduling and database I/O, not pure active CPU. One pair does not establish a timing effect. This compares executable workflows, not the effect of wording on agents. No new source access, paid model comparison, or hosted qualification.

## Answer

The revised workflow preserved correct counting and recovery, but no measured effectiveness outcome improved. Both arms re-evaluated the two eligible records on replay; neither duplicated stored records or changed the admitted result.

| Outcome | Baseline | Revised | Revised target |
|---|---:|---:|---|
| Planted defects missed | 0/1 | 0/1 | Met |
| Eligible records falsely refused | 0/2 | 0/2 | Met |
| Unaccounted input rows | 0/3 | 0/3 | Met |
| Initial / replay check evaluations | 2 / 2 | 2 / 2 | **Missed**: zero on replay |
| Admitted outcome | 2 checked, 1 failed, 1 unknown; status `unknown` | 2 checked, 1 failed, 1 unknown; status `unknown` | Met |

Both invocations of [the existing integration test](../../../tests/integration/test_mdm_quality_evidence_postgres.py) exited `0` (one passed in **5.18 s** and **4.43 s**, respectively). The staged/set-aside split remained **2 + 1 = 3**; checked/unknown was **2 + 1 = 3**. Replaying the lost report left the receipt bytes and mastering readback unchanged. The test also excludes the invented row values from the evidence.

| Local wall seconds | Baseline | Revised |
|---|---:|---:|
| Process launch to exit | 6.062 | 5.232 |
| Fixture setup / test call / teardown | 3.74 / 0.30 / 1.01 | 2.93 / 0.27 / 1.10 |
| Initial worker call / replay | 0.094 / 0.052 | 0.092 / 0.038 |

No operator or remote queue waited. Most elapsed time was fixture setup and teardown; startup, local scheduling and database wait are not separable from these wall times. The one matched pair does not establish a speedup. There was no model comparison, no proof about skill wording, no installed-skill trial, and no hosted or catalog qualification. The baseline test explicitly enables the MDM evidence check; the revised test uses its supported default. Both use the same local dependencies and invented configured inputs.

### Replay the measurement

In each pinned checkout, use the existing local dev interpreter and disposable Docker fixture. Leave shared or hosted connection variables unset. Run `tests/integration/test_mdm_quality_evidence_postgres.py::test_mdm_quality_receipt_survives_lost_report_and_is_admitted_once` with `pytest -q --durations=3 -p no:cacheprovider`. Wrap each `mastering_merge.execute` call with a wall timer and count calls to the real `mdm.quality.apply` whose block contains `fixture_name_allowed`. Delegate both functions to their originals. Report the per-call deltas and require a positive initial count; a missing signal is not a successful zero. The original test assertions remain the outcome oracle.

The revised [mastering worker](../../../edgar_warehouse/workers/mastering_merge.py#L279-L310) recognizes recorded batches and bypasses re-staging, but reconstructs their quality counts through `_quality_for_recorded`. Reusing the receipt's observation time preserves its bytes, not the evaluation work. [Decide when a lost-report replay can reuse MDM quality evidence](./gap-mdm-quality-replay-repeats-evaluation.md) owns the separate decision about safe reuse.
