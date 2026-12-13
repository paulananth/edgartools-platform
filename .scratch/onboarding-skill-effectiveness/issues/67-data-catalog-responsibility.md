# data-catalog: Define one responsibility

Type: task
Status: resolved
Priority: P1
Blocked by: 01, 19, 25, 61
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 1 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Own domains, glossaries, asset meaning and destination-independent publication expectations.

Inventory existing instructions against the neighboring owners: openmetadata or another destination skill owns API mechanics and readback. Reconcile the current index and references before moving any text.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-onboarding: Define one responsibility](./19-data-onboarding-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md); [data-governance: Define one responsibility](./61-data-governance-responsibility.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List decisions, inputs and outputs owned here using current repository evidence. [Decisions, artifacts and handoffs](../../../skills/data-catalog/SKILL.md#decisions-artifacts-and-handoffs) names the publication contract, its inputs and the inventory delivered to the destination. (2026-12-13 16:26 ET)
- [x] Assign each overlapping responsibility one authoritative owner and a named handoff. Reconciled the [shared index](../../../skills/data-platform/OWNERSHIP.md#the-contract), onboarding catalog handoff and quality definition route with the existing Governance and destination owners. (2026-12-13 16:26 ET)
- [x] Demonstrate the boundary on a source spanning multiple domains, a relationship asset and a quality definition published to one catalog; link retained work rather than duplicating it. The [Ownership trace](#ownership-trace) matched two domain memberships, one relationship type asset and one quality case against native readback. (2026-12-13 16:26 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2653); local links, reciprocal ownership rows, skill size, checklist, timestamps and whitespace passed. (2026-12-13 16:28 ET)
- [x] Learning → skill: [Decisions, artifacts and handoffs](../../../skills/data-catalog/SKILL.md#decisions-artifacts-and-handoffs) keeps the publication requirements in Data Catalog and sends native mapping and readback to the destination. Verified by the Ownership trace and the reciprocal shared index. (2026-12-13 16:26 ET)

## Answer

Data Catalog owns the **destination-independent publication contract**:
which approved domains, glossary terms, assets and associations a steward
should see and what evidence confirms the projection. The output is a
scoped inventory of stable logical identities, meanings and evidence gaps.
Its inputs and handoffs have separate authorities:

| Evidence or decision | Authoritative owner | What crosses the boundary |
| --- | --- | --- |
| Class, kind, relationship and domain vocabulary | [Data Modeling](../../../skills/data-modeling/SKILL.md) and the owning vocabulary in the Rules or `CONTEXT.md` | Approved definitions and identities; Data Catalog projects them and routes uncertainties back. |
| Source readings, assets and checks | [Data Onboarding](../../../skills/data-onboarding/CATALOG.md) or [Refining Rules](../../../skills/refining-rules/SKILL.md) for checked Rules; [Data Quality](../../../skills/data-quality/SKILL.md#decisions-artifacts-and-handoffs) for the check and failure action | Configured target, mappings, registered tables and versioned quality definitions. A definition does not need execution evidence; publishing a result does. |
| Which path and evidence a steward may trust | [Data Governance](../../../skills/data-governance/LINEAGE.md) | Neutral governed path with unsupported or unverified claims marked. |
| Load outcomes and recovery | [Data Operations](../../../skills/data-operations/SKILL.md) | Verified, scoped run and stored-output evidence, not an instruction for the catalog to execute. |
| Mapping native objects, publishing and reading them back | The selected destination, here [OpenMetadata](../../../skills/openmetadata/SKILL.md) | Receives logical scope, meaning and requirements; returns what it sent and independently read. Data Catalog judges whether that meets the publication contract. |

Repository baseline `07bdfebff`; the installed Data Catalog entrypoint
matched it before editing. The exact glossary, domain and type text moves
remain with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).
This decision does not edit the destination skill or move those passages.

### Ownership trace

The [Ownership contract](../../../arks/finance/sources/sec.ownership/source.yaml)
classifies reporting owners as Person and links them to an issuer from the
Company dataset. The retained [disposable-store proof](59-data-operations-generic-verification.md#answer)
verified two invented owner records, one Person and one director relationship
to the seeded Company. That proves the fixture's relationship, not any
catalog relationship fact or the standing presence of live links.

| Projection element | Configured meaning and native evidence |
| --- | --- |
| Two subjects | The reporting-owner dataset belongs to Person; the issuer master belongs to Company. The catalog plan and OpenMetadata 2.0.7 readback matched both table identities and both memberships. The source crosses subjects via a relationship, not by tagging one dataset as both. |
| Relationship vocabulary | The contract uses `EMPLOYED_BY` with the `director` capacity. Plan and readback matched one type asset and its description, with no membership in the endpoint domains. The plan puts its term in the Person glossary and emits zero relationship fact edges. Native glossary term membership and live relationship facts were not tested. |
| Quality definition | [Configured `legal_name_present`](../../../arks/finance/sources/sec.ownership/quality.yaml) checks `fields.legal_name` with the `exception` failure action. Native readback matched the case identity, asset link and configured description, and the shared definition's external `Other` platform. No result was read or inferred. |

The [retained local publication receipt](../../catalog-status/issues/02-repoint-the-catalog-credentials-to-8587.md)
records the published catalog. Loopback Hatchet run
`dc6d7566-73d4-4d7b-9831-8e50cc3a655a` compared the current planner's
scoped metadata and named native GETs; it did not republish, change settings
or run a load. Access audit: not applicable. These edits change no role,
login, grant, credential, connection or audited setting.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
