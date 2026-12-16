# openmetadata: Reconcile shared rules

Type: task
Status: resolved
Priority: P2
Blocked by: 02, 68, 73
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [openmetadata](../../../skills/openmetadata/SKILL.md)
Step: 2 of 6
Skill dependencies: data-catalog
Applicability: Conditional: OpenMetadata is the configured catalog destination.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: published native objects, readback reconciliation and separate status for each publication family.

Start from skills/openmetadata/SKILL.md: Readback and reconciliation traps, Operator outcome report, Pipeline execution boundary. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-catalog: Reconcile shared rules](./68-data-catalog-consistent-rules.md); [openmetadata: Define one responsibility](./73-openmetadata-responsibility.md)

Priority rationale: Conditional destination adapter consumes catalog expectations.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory each duplicated or conflicting instruction with its authoritative source and proposed disposition. [Inventory](#inventory) covers shared gates and native operations. (2026-12-16 06:56 ET)
- [x] Align the local phase with the shared rule decision while preserving explicit operator boundaries. The [skill boundary](../../../skills/openmetadata/SKILL.md) separates readback and data execution from permission to write, initialize or change workflow settings. (2026-12-16 06:56 ET)
- [x] Trace a routine path and a blocked path; confirm no new approval, provider access or switch-on authority was inferred. Reviewed both [traces](#traces) against the retained native evidence and scoped command paths; no operation ran. (2026-12-16 06:56 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Separate OpenMetadata readback from write authorization](https://github.com/paulananth/edgartools-platform/pull/2743) opened with scoped links, skill size, checklist, timestamps and whitespace verified. (2026-12-16 06:57 ET)
- [x] Learning → skill: [Quality publication](../../../skills/openmetadata/SKILL.md#quality-publication) distinguishes automatic load-time sends and a combined metadata/result publish from a load or result-only authorization. Traced against the current sender and per-load publisher. (2026-12-16 06:56 ET)

## Answer

Keep the common rules at [Data Catalog's shared rules](../../../skills/data-catalog/SKILL.md#shared-rules)
and the authoritative owners they reference. OpenMetadata applies those gates
to the selected destination, Rules revision, and exact owned scope. It
returns separate metadata, pipeline-status and quality-result outcomes.
There is no new approval path or authorization.

### Inventory

| Local instruction or conflict | Authority and disposition |
| --- | --- |
| Initialize before using an existing catalog; retry initialization on HTTP 401. | [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) and [OpenMetadata Deploy](../../../skills/openmetadata-deploy/SKILL.md). Initialization clears active AI Governance entities and may change credentials. Keep it in authorized lifecycle work; diagnose 401 privately with an authenticated read and route unresolved access to the credential owner. |
| Treat a publish, status request or draft mismatch as a reason to create missing Pipelines, reset objects or suspend a policy workflow. | [Catalog authorization](../../../skills/data-catalog/SKILL.md#shared-rules). Preserve the scoped repair and exact reset procedures under separate authorization; report a missing Pipeline or draft mismatch and route the prerequisite without writing. |
| Export catalog credentials before any load; run-grain results then send automatically. The unit-grain result command also reconciles metadata. | [Data Operations owns execution](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs). The catalog environment is only for authorized publication. Verified both command scopes against `bezalel/rules/quality_publish.py` and the catalog publisher. A load's successful execution does not grant either scope. |
| Keep private credentials and omit sensitive diagnostics; reporting the scheme and host can expose a private address. | [Platform credential rules](../../../skills/data-platform/SKILL.md#hard-stops) apply; use a logical destination name and version in public evidence. Keep local token mechanics in the private-connection guide. |
| A recipe for a connected example or a probe on a real table can be mistaken for approval to write or run tests. | [Testing](../../../skills/testing/SKILL.md), the map's scenario gate, and [Data Catalog qualification](../../../skills/data-catalog/SKILL.md#qualify-one-connected-example-first). Reuse matching proof, or authorize a disposable exact scope before a probe. Preserve unrelated assets and record the proof and its limits in the task. |
| Missing business meaning or unsupported behavior can invite runtime exceptions, provider lookups or live rule changes. | [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) and [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops). Use retained approved configuration; hand gaps to the owning phase. A provider request needs its own permission; a catalog approval state is not a Rules activation approval. |
| One publish or technical check can be read as confirmation of every metadata or execution claim. | [Catalog reporting](../../../skills/data-catalog/SKILL.md#report-publication-as-separate-outcomes). Bind matching native evidence to each family; a pipeline status is not a stored result and a quality definition is not a result. Preserve pending or partial scope. |

### Traces

- **Routine:** For an unchanged approved projection, reuse
  [the retained native observation](67-data-catalog-responsibility.md#ownership-trace):
  two domain memberships, one relationship type and one quality definition.
  That confirms checked metadata only. No result or run status follows. If
  freshness is uncertain, use authorized readback; do not resend or
  initialize just to recover evidence.
- **Blocked:** A metadata plan is green, but status references a missing
  Pipeline, the saved connection returns 401 and a per-load quality publish
  would also reconcile metadata without write authorization. Leave native
  confirmation and status/results pending or partial as applicable. Route
  the Pipeline to the metadata owner and access to the credential owner.
  Do not initialize, rotate credentials, reset, synthesize run evidence,
  reach a provider, write test objects, or switch on a Rules version.

These are document traces; no provider, catalog, initializer, proof or
source operation ran. Access audit: not applicable; no role, login, grant,
credential, connection or audited setting changed. No new operator ruling
was required. Baseline `d35d9beb8`; repository entrypoint, readback and
local-server guide differed from the installed copies. The exact semantic
text moves remain with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
