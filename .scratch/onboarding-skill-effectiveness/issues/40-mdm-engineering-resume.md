# mdm-engineering: Make progress resumable

Type: task
Status: resolved
Priority: P2
Blocked by: 04, 16, 39
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [mdm-engineering](../../../skills/mdm-engineering/SKILL.md)
Step: 4 of 6
Skill dependencies: data-modeling
Applicability: Conditional: choose mastering proof or investigate a demonstrated engine or storage gap; configuration remains the default.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record claim, affected policy and engine revisions, proof cohort, store identity and remaining unproved branches. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-onboarding or refining-rules when configuration suffices; separate implementation work for a real gap.

Start from skills/mdm-engineering/SKILL.md: Hard stops, Choose the cheapest proof, Independent installed qualification. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-modeling: Make progress resumable](./16-data-modeling-resume.md); [mdm-engineering: Make the entrypoint executable](./39-mdm-engineering-entrypoint.md)

Priority rationale: Conditional mastering proof or demonstrated engine gap.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for claim, affected policy and engine revisions, proof cohort, store identity and remaining unproved branches. [Resume a proof](../../../skills/mdm-engineering/SKILL.md#resume-a-proof) binds those fields per branch in the shared record. (2026-12-18 07:21 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The [walkthrough](#staged-proof-walkthrough) kept the staged checked PostgreSQL branch and selected only MySQL proof. (2026-12-18 07:21 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Seven offline routes matched, covering unchanged scope, changed policy, engine, cohort and store generation, a missing artifact, and the first unchecked branch. (2026-12-18 07:21 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Resume MDM proof from the shared record](https://github.com/paulananth/edgartools-platform/pull/2823) opened after offline routes, bundle portability, scoped links, skill size, tracker, timestamps and whitespace checks passed. (2026-12-18 07:23 ET)
- [x] Learning → skill: [Resume a proof](../../../skills/mdm-engineering/SKILL.md#resume-a-proof) keeps proof at branch scope and distinguishes reusable evidence, unresolved branches and Rules-version registration. Verified by staged resumption and the separate carry-forward capability record. (2026-12-18 07:21 ET)

## Answer

Use the [shared Resume record](../../../skills/data-platform/RESUME.md#the-record)
or an existing task record. Bind the exact claim, policy and running engine
revisions, cohort and required cases, evidence path and hash, and the
logical store and generation where a result depends on it. Keep checked
and unchecked branches and the first owning action separate. Reuse only
the evidence whose consumed inputs still match, preserve earlier evidence
against its own scope, and block a branch when its required evidence is
unavailable or inconsistent. Do not silently change a frozen run's pins.

Configuration goes to Data Onboarding for a new part or Refining Rules
for an existing feed. A reproducible unsupported operation goes to its
separate engineering ticket. Data Operations receives a frozen run ID for
operational recovery. The [carry-forward registration gap](../../record-carried-proof/issues/01-record-carried-proof.md)
remains outside this decision; a retained PR result is not registration
against the intended Rules version.

### Staged proof walkthrough

Stage a stop while checking whether rebuilding lookup results with unchanged
input leaves the same stored lookup rows on PostgreSQL and MySQL. Use the
[existing adapter case](../../../tests/storage_adapters/test_mastering.py#L232-L265)
to name the cohort. A private temporary record held SHA-256 references to
the [Company policy](../../../arks/finance/rules/merge/kinds/company.yaml),
[lookup implementation](../../../bezalel/mastering/lookups.py) and cohort
file. The PostgreSQL result, both store generations and interrupted state
were invented; no adapter proof is claimed.

| Recorded and intended evidence | First unchecked action |
| --- | --- |
| Matching inputs; PostgreSQL marked checked, MySQL unchecked | MDM Engineering: qualify only the MySQL lookup branch with the same case and applicable engine contract. The staged PostgreSQL branch is not repeated or treated as MySQL evidence. |
| Both checked and matching | Refining Rules: reuse the supported configuration handoff; no repeated proof or new registration is inferred. |
| Policy file, engine implementation or cohort changes | MDM Engineering: reopen the affected proof starting with PostgreSQL in this staged order. A prior pass cannot establish results under the changed input. |
| Only the PostgreSQL store generation changes | MDM Engineering: reopen that store-bound proof, not unrelated branches. The earlier result stays attached to its original generation. |
| Required artifact missing | MDM Engineering: stop the affected proof and reconcile its evidence reference; do not fabricate the result or start a replacement run. |

The seven cases exercised the existing `route_next_action` behind
`bezalel plan route`, with network and subprocess execution denied. The
walkthrough supplies checked identities and order; the router does not
validate results or grant permissions. No local Hatchet container was
listed, so the walkthrough ran directly. No MDM engine, store or provider
operation ran. At baseline `8fe6d5fbb`, both installed MDM Engineering
entrypoints matched the repository copies. Access audit: not applicable;
no access configuration changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
