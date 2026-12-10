# data-onboarding: Specify generic verification

Type: task
Status: resolved
Priority: P0
Blocked by: 05, 17, 22, 29
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 5 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a multi-part source with master, reference and transaction parts, then an interrupted configuration build.

Required observable proof: load one configured example through shared workers into PostgreSQL, reconcile master and Silver links, then prove unchanged replay creates no duplicates. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [data-onboarding: Make progress resumable](./22-data-onboarding-resume.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record the revised Given–When–Then scenarios; the operator approved S1–S3 before test implementation: “approve the revised scope go ahead”. (2026-12-09 20:04 ET)
- [x] Load both configured targets through the shared loader and workers on disposable PostgreSQL 16; reconcile the stored identities and links and verify the unchanged replay. (2026-12-09 20:04 ET)
- [x] Record [stored outcomes and limits](#answer) from independent PostgreSQL queries and Change Journal skip behavior; run the staged workbook check separately. (2026-12-09 20:04 ET)
- [x] Publish proof and guidance in [PR #2535](https://github.com/paulananth/edgartools-platform/pull/2535), with the affected checks under [Validation](#validation). (2026-12-09 20:05 ET)
- [x] Learning → skill: [Prove the configured path](../../../skills/data-onboarding/LOAD.md#prove-the-configured-path) requires exact row and link readback and observes both zero selected work and unchanged stored outcomes on replay. (2026-12-09 20:04 ET)

## Approved scenarios

On `687b11474` from `origin/main`, blockers 05, 17, 22 and 29 are resolved and the installed `data-onboarding` entrypoint matches the repository copy. Proposed proof: one disposable local PostgreSQL store, two invented Form 4 submissions from the [Ownership fixture](../../../tests/integration/test_ownership_target_postgres.py), and the configured `mastering` and `silver` targets. Both submissions name the same director and issuer. Seed only the invented issuer prerequisite; use the published transaction-code pin. No provider request, shared-store write, hosted activation or new code-set version is in scope.

| Scenario | Given | When | Then |
|---|---|---|---|
| S1 — One delivery across parts | The two invented receipted submissions, the invented issuer Company, checked Ownership contracts, the pinned transaction codes, and registered Silver specs | Load the `mastering` and `silver` targets through the normal worker path and verify the configured links | The two owner records identify one Person and resolve their director relationship to the seeded Company. Silver has two owner rows, two non-derivative transactions and two non-derivative holdings, keyed to the two filings. Check the transactions' raw code and its pinned label, verify the owner and issuer link endpoints using the configured source keys, and reconcile all rows including any refused or unresolved records. Silver keeps its own facts and link keys, not mastered fields. |
| S2 — Unchanged replay | The same capture, targets, rules, pins and destination after S1 | Run the same targets again without force | No new documents are selected under the same processing identity, and exact stored master, relationship, Silver row and binding identities and counts remain unchanged. |
| S3 — Interrupted build | The staged Ownership workbook checkpoint in [ticket 22](22-data-onboarding-resume.md#staged-walkthrough) with upstream steps checked and workbook consistency unchecked | Resume with the matching recorded identities, then evaluate a changed workbook separately | Select the scoped workbook check first without regenerating it or rerunning completed configuration checks. A different workbook digest reopens its review and dependent proof without invalidating independent configuration evidence. This is a staged walkthrough, not a simulated process crash. |

The existing worker test qualifies Silver in isolation: it omits the Change Journal step and runs with empty MDM. It cannot stand in for S1–S2. Reuse its invented fixture and the existing configured loader and disposable-store harness; any unexpressible behavior is recorded as a capability gap, not addressed with source-specific runtime logic.

The approval covers only S1–S3 in disposable local PostgreSQL and the offline workbook walkthrough. It grants no provider access or activation.

## Answer

**S1–S2: passed on disposable PostgreSQL 16.** One bounded proof reused the
[store bootstrap](../../../infra/scripts/local-test-stores.py), the [invented receipt builder](../../../tests/integration/test_ownership_target_postgres.py),
and [the configured loader](../../../edgar_warehouse/rules/loading.py) without
replacing any worker or Journal behavior. Bootstrap seeded only one invented
issuer through the shared Merge Stage and registered the exact Silver specs.
The loader ran the two declared targets on the same two receipts and used the
existing reference pin, with no source or runtime code changes.

| Evidence | Initial readback | Unchanged replay |
|---|---|---|
| `mastering` | 2 documents, 1 complete run; 2 owner records bound to 1 Person; 1 director relationship to the issuer Company | 0 processed, 2 skipped by the Journal, 0 runs |
| `silver` | 2 documents, 1 complete run; 2 owner rows, 2 transactions and 2 holdings; expected pinned code label; 8 expected link endpoints resolved | 0 processed, 2 skipped by the Journal, 0 runs |
| Reconciliation | Exact fixture keys, 0 set-aside rows and 0 open reviews; no fixture master names, master IDs or director capacity copied into the fact or owner rows | Byte-equivalent ordered row readback in MDM master and record, Silver relationship and binding, and both source Silver tables |

The container and its disposable volume were removed. This proves the configured
targets and published pin for the invented fixture; it does not qualify new
reference publication, all filing forms, full input coverage or hosted execution.

**S3: staged walkthrough passed.** All five recorded source, quality, spec and
workbook digests match the checkout, and the prior workbook bytes do not.
The first unchecked action, `rules mapdoc check --only sec.ownership`, passed.
The changed workbook reopens its review and dependent proof, not the independent
configuration check. No crash or worker recovery is claimed.

## Validation

- 198 genericity and skill-text checks and 15 command, bundle and ownership checks passed.
- The guide and ticket links resolved. `git diff --check` passed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
