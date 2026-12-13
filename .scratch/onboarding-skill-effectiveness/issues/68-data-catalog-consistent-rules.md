# data-catalog: Reconcile shared rules

Type: task
Status: resolved
Priority: P1
Blocked by: 02, 20, 26, 62, 67
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 2 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: business metadata and a destination-neutral publication and reconciliation contract.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-onboarding: Reconcile shared rules](./20-data-onboarding-consistent-rules.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md); [data-governance: Reconcile shared rules](./62-data-governance-consistent-rules.md); [data-catalog: Define one responsibility](./67-data-catalog-responsibility.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory each duplicated or conflicting instruction with its authoritative source and proposed disposition. [Inventory](#inventory) covers approval, switch-on, provider access, secrets, configuration, proof, scenarios and completion. (2026-12-13 16:48 ET)
- [x] Align the local phase with the shared rule decision while preserving explicit operator boundaries. [Shared rules](../../../skills/data-catalog/SKILL.md#shared-rules) points to the authoritative gates; the [onboarding handoff](../../../skills/data-onboarding/CATALOG.md#catalog-publication-handoff) no longer treats a merge as publication authority. (2026-12-13 16:48 ET)
- [x] Trace a routine path and a blocked path; confirm no new approval, provider access or switch-on authority was inferred. Reviewed both [document traces](#traces) against the named gates. No catalog or source operation ran. (2026-12-13 16:48 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2655); Hatchet documentation checks passed for local links, skill size, checklist, timestamps and whitespace. (2026-12-13 16:50 ET)
- [x] Learning → skill: [Shared rules](../../../skills/data-catalog/SKILL.md#shared-rules) separates authorization from a plan, proof, merge or readback; [Completion](../../../skills/data-catalog/SKILL.md#completion) gives each unverified dimension an owner. Verified in the routine and blocked traces. (2026-12-13 16:48 ET)

## Inventory

Use explicit operator rulings, `CLAUDE.md`, `CONTEXT.md` and the owning
skill in that order, as established by [Data Platform — Reconcile shared rules](02-data-platform-consistent-rules.md#inventory).
Use the settled [onboarding decisions](20-data-onboarding-consistent-rules.md#open-decisions)
on findings, designed keys, mappings and switch-on; catalog work does
not create a second approval path.

| Local instruction or gap | Authoritative home and disposition |
| --- | --- |
| The onboarding catalog guide said to publish after the implementation PR merged. Its proof and reset procedure could also be read as permission to write. | [Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) and `CONTEXT.md`'s Rule Activation Approval: a merge, plan or proof grants neither publication nor source activation. Reset and native writes go to the selected destination and require independently authorized scope. |
| First-example operator review stood beside routine reconciliation without a scope distinction. | [CLAUDE.md](../../../CLAUDE.md), “Talking with the operator”: retain review of a first connected example before expanding a new presentation. Do not repeat that review for unchanged approved scope or treat it as consent to publish, reset or switch on. |
| The qualification section repeated authorized-account and private-secret restrictions. An operator could also read a destination capability reference as permission to contact a data provider. | [Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) own provider and credential handling. Use retained configuration; obtain permission for an actual provider request. Public evidence contains logical destination names, versions and counts, not data values, addresses or credentials. |
| Catalog naming, plan output and an API write could be mistaken for changes to the source contract or for authority to patch missing native behavior. | [Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) and the existing [catalog responsibility](67-data-catalog-responsibility.md#answer): meaning comes from reviewed configuration. Report capability gaps to the implementation owner; no source-specific runtime exception. |
| Qualification, portability and onboarding each restated the connected proof, repeat and cleanup rules; none of those prose recipes was approval for a new scenario. | [Testing](../../../skills/testing/SKILL.md) and the map's explicit scenario gate. Reuse matching proof; get operator approval before writing or executing a new scenario's test. Keep the generic connected evidence in one catalog section and native mechanics in the destination skill. |
| Plan, send, native readback and execution results were described in several places. Technical success can hide unverified business associations. | [Catalog reporting](../../../skills/data-catalog/SKILL.md#report-publication-as-separate-outcomes), [Data Governance evidence](../../../skills/data-governance/LINEAGE.md#coverage-and-evidence-gaps) and [Data Quality's result gate](../../../skills/data-quality/SKILL.md#publish-quality-meaning-to-the-business-catalog). A green technical check does not confirm uncovered dimensions; a native quality definition supplies no executed result. |

## Answer

Data Catalog consumes approved business metadata, checked configuration
and the governed path. It hands the destination the same logical
identities, associations and evidence requirements for every projection.
The destination owns authorized writes and native comparisons. Missing
scope, access, execution evidence and capability are separate blockers;
each gets an owner and no unsupported completion claim.

`origin/main` was `8ac27a20b` at the start. The installed entrypoint
differed from the repository; both installed references matched. The
repository copy is the one changed. The exact text moves remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).
No destination skill text was moved, and this reconciliation did not
require any new operator ruling.

## Traces

- **Routine, already approved scope:** a checked Ownership configuration
  has a matching catalog version and retained metadata confirmation for two
  subjects, one relationship type and one quality definition. Use [the
  existing readback](67-data-catalog-responsibility.md#ownership-trace) for
  exactly those dimensions. Do not infer live relationship facts, a quality
  result or approval of another publication. No new review or test is
  needed for that unchanged scope.
- **Blocked, first projection with missing meaning and no write
  authorization:** the reviewed contract lacks a field definition, a
  provider request is suggested, and a merge is offered as authority to
  reset and publish. Keep the definition and dependent scope pending, route
  it to the configuration owner and use retained evidence first. If a
  provider request is needed, it requires separate permission. Without
  authorized scope, do not test-write, reset or publish. Keep missing
  native readback and run evidence unconfirmed even if a technical check
  was green. No source rule approval or switch-on follows.

These are document traces, not new runs or readback. Access audit: not
applicable. No role, login, grant, credential, connection or audited
setting changes.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
