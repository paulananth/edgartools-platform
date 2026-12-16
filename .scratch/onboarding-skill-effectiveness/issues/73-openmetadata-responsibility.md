# openmetadata: Define one responsibility

Type: task
Status: resolved
Priority: P2
Blocked by: 01, 67
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [openmetadata](../../../skills/openmetadata/SKILL.md)
Step: 1 of 6
Skill dependencies: data-catalog
Applicability: Conditional: OpenMetadata is the configured catalog destination.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Own OpenMetadata object mapping, supported publication commands and API readback; business meaning remains in data-catalog.

Inventory existing instructions against the neighboring owners: data-catalog judges semantic completeness; data-operations owns source execution. Reconcile the current index and references before moving any text.

Start from skills/openmetadata/SKILL.md: Readback and reconciliation traps, Operator outcome report, Pipeline execution boundary. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-catalog: Define one responsibility](./67-data-catalog-responsibility.md)

Priority rationale: Conditional destination adapter consumes catalog expectations.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List decisions, inputs and outputs owned here using current repository evidence. The [skill contract](../../../skills/openmetadata/SKILL.md) and [shared index](../../../skills/data-platform/OWNERSHIP.md#the-contract) name the native scope and separate outcomes. (2026-12-16 06:41 ET)
- [x] Assign each overlapping responsibility one authoritative owner and a named handoff. Data Catalog receives matching native observations and gaps; Data Operations supplies execution evidence, not the catalog; the destination owns API reconciliation. (2026-12-16 06:41 ET)
- [x] Demonstrate the boundary on successful publication, a partial API failure, stale objects and an unchanged second publication; link retained work rather than duplicating it. The [evidence trace](#evidence-trace) separates the observed receipts, scoped repeats and partial-failure contract. (2026-12-16 06:41 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Define OpenMetadata’s native publication responsibility](https://github.com/paulananth/edgartools-platform/pull/2741) opened with local links, skill size, checklist, timestamps and whitespace checked. (2026-12-16 06:42 ET)
- [x] Learning → skill: [Readback and reconciliation](../../../skills/openmetadata/READBACK.md#readback-and-reconciliation-traps) checks the attempted scope after an interrupted send; it does not replay writes just to recover diagnostics. Verified against the retained HTTP 400 incident and current CLI outcome contract. (2026-12-16 06:41 ET)

## Answer

OpenMetadata owns native object mapping, supported publication commands,
owned-scope reconciliation and independent API readback. It takes the
approved logical inventory and confirmation criteria from
[Data Catalog — Define one responsibility](67-data-catalog-responsibility.md#answer),
the selected Rules revision, and the authorized destination scope.
It returns distinct plan, send and readback outcomes, and names each
unverified dimension. Only Data Catalog decides semantic completeness.

The [governed path](../../../skills/data-governance/LINEAGE.md) is input,
not something the adapter infers from the native graph. Data Operations
owns the run and supplies verified status or quality evidence; Bookkeeping
and the Journal retain their own evidence. A catalog Pipeline or test case
neither executes a source nor verifies a result. Local instance lifecycle
goes to [OpenMetadata Deploy](../../../skills/openmetadata-deploy/SKILL.md),
not to publication or source processing.

The exact business-meaning passages remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).
This ticket changes ownership and outcome guidance, not those passages.
Repository baseline `96b1d33da`; the installed entrypoint and readback
guide differ. No installed skill was changed.

### Evidence trace

| Condition | Retained evidence and owning action |
| --- | --- |
| Successful publication | The [local publication receipt](../../catalog-status/issues/02-repoint-the-catalog-credentials-to-8587.md) records 695 write requests and no differences in its checked readback. OpenMetadata confirms that scope, not every business dimension or source execution. |
| API error during publication | [A publish removes a quality case that holds results](https://github.com/paulananth/edgartools-platform/pull/2738) records an HTTP 400 while retiring cases. The current CLI's partial path keeps the failed stage and completed request count when earlier writes succeeded. The retained incident does not give that count; do not invent it or assume rollback. The native owner checks the attempted scope before any authorized retry. |
| Stale owned object | The [approved exposure publication proof](../../snowflake-openmetadata-autoontology-connectivity-20261116/issues/03-publish-manifest-to-openmetadata.md) removed a dropped table from its own service and read back 17 from the original 18; restoring the manifest returned 18. A steward tag survived republishing. Scope comes from the owned manifest, not from mere presence in the catalog. |
| Unchanged second publication | The same scoped exposure proof reported no removals, no tag writes and zero version changes across its 18 tables on repeat. That is evidence for that publication path and scope, not blanket idempotency for all OpenMetadata objects. Reuse matching evidence rather than running a new send to recreate it. |

These are retained observations and a read-only document trace of the
current CLI, not new publication, reset, readback or execution. Access
audit: not applicable; no role, login, grant, credential, connection or
audited setting changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
