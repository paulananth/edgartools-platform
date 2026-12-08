# data-quality: Specify generic verification

Type: task
Status: resolved
Priority: P0
Blocked by: 05, 11, 17, 28
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-quality](../../../skills/data-quality/SKILL.md)
Step: 5 of 6
Skill dependencies: data-profiling, data-modeling
Applicability: Every source with field constraints, defects or downstream quality obligations.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: valid and invalid rows, a deferred identity and a failing check that must survive into stored quality evidence.

Required observable proof: send valid, flagged and deferred records through the real configured checks and assert stored outcomes and complete row accounting. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-quality/SKILL.md: plan, measure, decide, write, Publish quality meaning to the business catalog. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-profiling: Specify generic verification](./11-data-profiling-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [data-quality: Make progress resumable](./28-data-quality-resume.md)

Priority rationale: Measured checks and dispositions prevent unsafe mappings.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Operator approved scenarios S1–S4 and reuse of the existing PostgreSQL integration test before proof. (2026-12-03 22:22 ET)
- [x] Ran valid, flagged and identity-deferred records through the configured mastering worker and Bookkeeping. The PostgreSQL integration test passed. (2026-12-03 22:22 ET)
- [x] Recorded stored outcomes, complete accounting and proof limitations below. (2026-12-03 22:22 ET)
- [x] Publish the scoped evidence in [Resolve generic Data Quality verification](https://github.com/paulananth/edgartools-platform/pull/2498); the affected PostgreSQL proof passed on the rebased branch. (2026-12-07 19:52 ET)
- [x] Learning → skill: none; the existing generic harness covers the required boundary. (2026-12-03 22:22 ET)

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.

## Answer

The approved scenarios below use the existing generic integration test, without new test code.

### Proposed scenarios (Given–When–Then)

All records are invented. The source differences are the registered contract and check configuration only.

- **S1 Valid row passes.** Given the registered check `in_set@1` on `fields.name` with an allowed value, when a batch holds
  one record with that value, then the record is staged and stored evidence counts it as checked with `rows_failed` 0.
- **S2 Invalid row is flagged and kept.** Given the same check with `on_fail: flag`, when a record holds a value outside the
  set, then the record is staged, not set aside; stored evidence names the check id, kind and rule version with
  `rows_failed` 1; and the record's value appears nowhere in the stored evidence.
- **S3 Deferred identity stays unknown.** Given `missing_record_identity` is listed as non-blocking and a record has no key,
  when the batch runs, then the record is set aside under that reason and counted as `rows_unknown`, never as a pass or a fail.
- **S4 Failing check reaches admitted evidence with closed row accounting.** Given S1–S3 records in one unit, when Bookkeeping
  admits the run, then the admitted check row shows `rows_checked` 2, `rows_failed` 1, `rows_unknown` 1, status `unknown`;
  `rows_checked + rows_unknown` equals `rows_expected` (3); and staged plus set-aside records equal the input count (3).

### Observed proof

`uv run --extra mdm-runtime --group dev pytest -q -p no:cacheprovider tests/integration/test_mdm_quality_evidence_postgres.py` — **1 passed in 4.92 s** on disposable PostgreSQL 16. The test staged two rows, set one aside for missing identity, and admitted one failure and one unknown into Bookkeeping. Synthetic names did not leak into the receipt or admitted evidence. Replaying the lost report left stored counts unchanged.

Rebased proof at `0923abe92`: [the existing PostgreSQL integration test](../../../tests/integration/test_mdm_quality_evidence_postgres.py) passed in **5.52 s** on disposable PostgreSQL 16. The proof used the rebased repository code, not the installed skill copy, which differs. No test code or source configuration changed.

This proves all four outcomes for one invented source and one configured check. It does not qualify other adapters, additional checks, or hosted publication.
