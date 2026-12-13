# refining-rules: Specify generic verification

Type: task
Status: resolved
Priority: P2
Blocked by: 05, 23, 29, 34
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 5 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a new mapping on an existing feed, a changed identifier rule and an unchanged delivery.

Required observable proof: run the same pinned capture under the relevant revision and assert intended identity and quality changes plus unchanged replay behavior. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-onboarding: Specify generic verification](./23-data-onboarding-generic-verification.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md); [refining-rules: Make progress resumable](./34-refining-rules-resume.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios before test implementation. The operator approved all three: “approve all three go ahead”. (2026-12-13 06:50 ET)
- [x] Run the same pinned capture using the normal Ownership `mastering` loader in the baseline and both isolated candidate stores; both unchanged replays selected zero new work. Verified through Hatchet. (2026-12-13 06:56 ET)
- [x] Record stored outcomes, affected checks and limitations. [Answer](#answer) reconciles source records, Person bindings, published relationship endpoints, open reviews, durable quality evidence and exact Journal receipts. (2026-12-13 06:56 ET)
- [x] Publish the scoped change and evidence in [Verify Refining Rules deltas through configured loads](https://github.com/paulananth/edgartools-platform/pull/2633). All 246 scoped Hatchet checks passed, as did the link, checklist and whitespace checks. (2026-12-13 06:58 ET)
- [x] Learning → skill: [check and load](../../../skills/mdm-engineering/REFINING-RULES.md#check-and-load) compares the same pinned input across independently seeded versions, then checks exact replay within the candidate's original store generation. Verified by the approved cases. (2026-12-13 06:56 ET)

## Approved scenarios

Use the existing [invented Form 4 fixture builder](../../../tests/integration/test_ownership_target_postgres.py),
[disposable store bootstrap](../../../infra/scripts/local-test-stores.py) and
[configured loader](../../../edgar_warehouse/rules/loading.py). Prepare one
receipted capture with two invented director filings for the same invented
issuer, with distinct reporting-owner CIKs. Seed the same invented issuer
and a Person holding the first CIK through the Merge Stage in each store.
Use separate disposable PostgreSQL 16 stores for the baseline and two
candidates so neither candidate rewrites existing production bindings and
the other candidate cannot account for a change. Read exactly the same capture
bytes, target, reference pins and as-of across arms. The repository skill
at `1df680f89` had SHA-256 prefix `f0fc1739`; the installed copy began
`19fc09b4` and is not under test.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Mapping and quality on an existing feed | Both filed names have letters and classify as Persons under the existing rule. A fixture-only revision changes only the mapped legal-name casing and adds a versioned `flag` check on that mapped value, with one passing and one failing case. It keeps the Record Key, CIK mapping and classification rule. | Process the same two filings through the declared Ownership `mastering` target under the baseline and the mapping/quality revision. | Read back two accepted owner records at the same keys with the expected original versus mapped values. In both arms, the pre-seeded holder keeps its Person and the unseen CIK creates exactly one Person: no split, cross-bind or extra master. Verify both exact file receipts per arm and that the candidate's durable quality evidence records two checked, one failed, zero unknown for the new check. The flagged record remains stored; the receipt contains no source names. |
| S2 — Versioned identifier-rule change | The baseline issued-CIK rule can create on a miss. A separate fixture-only revision changes only that rule's no-match behavior to wait for review, with a new rule version enabled in the disposable trial policy only. | Load the same capture and compare with the baseline. | The existing CIK still binds to the seeded Person. The unseen CIK does not create or join a Person; the exact unmatched source subject is recorded in open review. Reconcile both file receipts and the completed run without counting review as a file refusal or as a matching success. |
| S3 — Unchanged delivery under each candidate | The candidates' completed run evidence is tied to the immutable capture, exact processing identity and original store generation. | Repeat each candidate's ordinary load with no force and no changes to its inputs, rules or store. | Both files are skipped per candidate and no new runs are submitted. Exact relevant stored rows, bindings, open reviews, quality evidence and processed-file receipts are unchanged. |

Approval covers only invented data, temporary candidate configuration and
local disposable execution, including the trial-policy entry in S2. No
provider request, shared-store write, live policy switch-on, hosted action or
runtime change is in scope. If the configured path cannot produce a required readback,
record the demonstrated gap separately instead of weakening the scenario.

## Answer

All three approved scenarios passed through `edgar-warehouse load` at the
declared run grain on disposable PostgreSQL 16. The proof used repository
code at `1df680f89`, one receipted invented capture, the same reference
pins and only the approved temporary configuration differences. The
complete three-arm run took 46 seconds through local Hatchet.

| Scenario | Observed readback |
| --- | --- |
| S1 — Mapping and quality | Baseline and candidate each retained both exact owner keys, two distinct Persons, and two director relationships to the seeded issuer. The seeded Person kept the known CIK; the unseen CIK created one Person. Candidate source assertions contained the expected mapped names. Only the failing record carried the flag. The durable merge receipt named the exact run, step and quality version, with 2 checked, 1 failed and 0 unknown. It did not contain either source name. |
| S2 — Identifier-rule version | The candidate bound the known CIK to the seeded Person and recorded the exact unseen owner subject in one open `binding_required` review, with no bound master for that subject. Independent readback found 1 Person, 1 published owner binding and 1 director relationship, not the baseline's 2 of each. |
| S3 — Unchanged replay | Both candidates skipped their 2 files, submitted 0 runs, and preserved exact MDM and Silver readbacks, review rows, durable worker quality receipts, processed-file receipts and the original store generation. |

Each initial arm processed 2 files in 1 complete run and produced 2 exact
Journal file receipts. The one capture manifest was unchanged, while each
arm had a distinct target processing identity. Only the mapping candidate
changed the frozen source Rules digest; only the identifier candidate
changed the full matching policy digest.

The durable quality evidence was the checked merge worker output at run
grain, not a unit-grain Bookkeeping admission or catalog publication.
The identifier trial was measured in a store that had not previously
accepted either filing. It does not prove revocation or rematching of
accepted bindings. Temporary candidate files were not a production Rules
release. No provider request, shared-store access, hosted run or live
switch-on was performed; the disposable containers and volumes were removed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
