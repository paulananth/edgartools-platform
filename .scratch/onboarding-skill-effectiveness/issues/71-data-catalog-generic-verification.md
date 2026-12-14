# data-catalog: Specify generic verification

Type: task
Status: claimed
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

- [ ] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation.
- [ ] Use the existing generic path to compare intended domains, glossary associations, quality meaning and lineage with destination readback rather than HTTP acknowledgments.
- [ ] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Proposed scenarios — awaiting approval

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
is in scope. Do not implement or run these checks until the operator
approves the scenarios.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
