# data-catalog: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 23, 29, 65, 70
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 5 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a source spanning multiple domains, a relationship asset and a quality definition published to one catalog.

Required observable proof: compare intended domains, glossary associations, quality meaning and lineage with destination readback rather than HTTP acknowledgments. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-onboarding: Specify generic verification](./23-data-onboarding-generic-verification.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md); [data-governance: Specify generic verification](./65-data-governance-generic-verification.md); [data-catalog: Make progress resumable](./70-data-catalog-resume.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all three go ahead” for [S1–S3](#approved-scenarios), limited to read-only verification of the existing local catalog. (2026-12-13 21:08 ET)
- [x] Use the existing generic path to compare intended domains, glossary associations, quality meaning and lineage with destination readback rather than HTTP acknowledgments. [Answer](#answer) records the native GET comparisons and the wrong-action control. (2026-12-13 21:13 ET)
- [x] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof. Both memberships, the type and glossary annotation, the quality case and linked definition, and both directed outputs matched. (2026-12-13 21:13 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2665); local links, checklist, timestamps and whitespace checked. (2026-12-13 21:13 ET)
- [x] Learning → skill: none new. The exact case-reference check follows [OpenMetadata readback guidance](../../../skills/openmetadata/READBACK.md#readback-and-reconciliation-traps): explicitly request a relationship field before judging its absence. (2026-12-13 21:13 ET)

## Approved scenarios

Use the repository catalog guidance at `342e95d8b`; the installed entrypoint
and portability reference differ, while the model reference matches.
Use the existing generic plan against the selected assembled finance Rules,
and named native GETs on the already-published local OpenMetadata scope.
The [Ownership trace](67-data-catalog-responsibility.md#ownership-trace)
and [governed-output proof](65-data-governance-generic-verification.md#answer)
are prior evidence, not a substitute for the missing glossary and quality
association checks. Derive expectations independently from configuration,
the pinned relationship vocabulary and the governed path.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Ownership across two domains | The [Ownership contract](../../../arks/finance/sources/sec.ownership/source.yaml) identifies a Person reporting owner and a linked Company issuer with a separate master. | Compare the plan and native named table and domain reads. | Verify the reporting-owner dataset's Person membership and the issuer master's Company membership by identity. The modeled link does not make the same dataset a member of both domains. |
| S2 — Relationship vocabulary and glossary association | Ownership uses `EMPLOYED_BY` with the `director` capacity, and the pinned vocabulary supports the type. | Read the native type asset, term and table tags, and compare with the configured type, vocabulary home and intended annotation. | Verify the type definition and permitted ends, the `person.EMPLOYED_BY` term, and the exact Glossary association on the type asset. The asset does not become a member of its endpoint domains. Treat these as vocabulary, not evidence or absence of any live relationship facts. |
| S3 — Quality meaning and directed output lineage | The [quality configuration](../../../arks/finance/sources/sec.ownership/quality.yaml) defines `legal_name_present` on the reporting-owner dataset, while the governed Silver target declares `land_owner` outputs to the owner table and Change Journal. | Read the named test case and its definition, and the selected step's native lineage. Compare each with its own contract. | Verify the case identity, dataset link, checked field and `exception` failure action in the case metadata, and the case's reference to the external test definition. Verify the exact directed output associations from the Silver step. Neither a case nor a stored edge is execution evidence. Substitute `flag` for the expected failure action and require a mismatch against unchanged readback. |

Use the [destination's readback guidance](../../../skills/openmetadata/READBACK.md);
compare exact endpoint and asset identities, not HTTP success or totals.
Keep the plan, retained publication and fresh readback separate. If a
required object or readback is missing, record the exact gap rather than
using a fake API or changing the destination. No publication, republish,
reset, cleanup, deployment, provider request, source load or access change
is in scope. The approval covers the three read-only comparisons and the
expected-value negative control.

## Answer

Derive the expected domains, type meaning, annotations, quality contract
and directed output edges from the source and pinned Rules. Compare
those expectations separately with the configured plan and the existing
destination's native metadata. Use the destination's exact object and
relation fields, not the publish response or an unqualified list.

| Scenario | Observed on OpenMetadata 2.0.7 |
| --- | --- |
| S1 — Ownership across two domains | Both domain identities and both named memberships matched: the reporting-owner dataset belongs to Person and the issuer master to Company. The reporting-owner dataset is not assigned to Company. |
| S2 — Relationship vocabulary | The `EMPLOYED_BY` asset matched its pinned definition, Person → Company ends and director capacity. It was not a member of either endpoint domain. The native `person.EMPLOYED_BY` term belonged to the Person glossary, and the type asset carried the exact association with source `Glossary`. This is vocabulary, not a relationship fact. |
| S3 — Quality and output lineage | The `legal_name_present` case identity and dataset link matched, along with `present@1`, `fields.legal_name`, and `exception`. Its native reference matched the external `Other` test definition. Both directed edges from `land_owner` matched: to `insider_reporting_owner` and to the processed-files Change Journal. Substituting expected `flag` identified exactly the failure action as a mismatch against unchanged readback. |

The generic planner and scoped native GETs ran in loopback Hatchet
`87c49ab1-30a7-40ef-92df-950a5faaa19b`. Three selected assembled inputs
matched the checked-in configuration. The default case response did
not include a `testDefinition` reference; a targeted native GET with
`fields=testDefinition` returned the reference, which matched the
separately read definition's native identity. The default omission was
not stored drift or a capability gap.

The [retained publication receipt](../../catalog-status/issues/02-repoint-the-catalog-credentials-to-8587.md)
is evidence of the existing publication, not a new send. The verification
sent no catalog writes, provider requests or source operations. Scope is
the named assets and associations, not all catalog fields, live
relationship facts, executed quality results, or publisher repeatability
and cleanup. No implementation gap was demonstrated within the approved
scope. The exact business-meaning text moves remain with the separate
catalog routing ticket.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
