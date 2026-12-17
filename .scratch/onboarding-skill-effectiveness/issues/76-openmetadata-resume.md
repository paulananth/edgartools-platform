# openmetadata: Make progress resumable

Type: task
Status: resolved
Priority: P2
Blocked by: 04, 70, 75
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [openmetadata](../../../skills/openmetadata/SKILL.md)
Step: 4 of 6
Skill dependencies: data-catalog
Applicability: Conditional: OpenMetadata is the configured catalog destination.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record configured destination identity, expected object inventory, published revisions and unresolved readback differences. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-catalog judges semantic completeness; data-operations owns source execution.

Start from skills/openmetadata/SKILL.md: Readback and reconciliation traps, Operator outcome report, Pipeline execution boundary. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-catalog: Make progress resumable](./70-data-catalog-resume.md); [openmetadata: Make the entrypoint executable](./75-openmetadata-entrypoint.md)

Priority rationale: Conditional destination adapter consumes catalog expectations.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for configured destination identity, expected object inventory, published revisions and unresolved readback differences. [Resume native publication](../../../skills/openmetadata/READBACK.md#resume-native-publication) binds evidence to each publication family in the shared record. (2026-12-16 20:27 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The [walkthrough](#staged-resume-walkthrough) selected read-only metadata reconciliation, not a resend. (2026-12-16 20:27 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Six offline routing cases matched, including separate inventory, destination and run-evidence changes. (2026-12-16 20:27 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Resume OpenMetadata publication by its attempted scope](https://github.com/paulananth/edgartools-platform/pull/2780) opened with six offline routes, scoped links, size, checklist, timestamps and whitespace verified. (2026-12-16 20:28 ET)
- [x] Learning → skill: [Resume native publication](../../../skills/openmetadata/READBACK.md#resume-native-publication) reads the attempted family rather than taking a general catalog check or a status write as proof of a prior status or result send. Verified by the staged route and current CLI and API-call paths. (2026-12-16 20:27 ET)

## Answer

Resume from the [shared record](../../../skills/data-platform/RESUME.md#the-record)
with [Data Catalog's evidence fields](../../../skills/data-catalog/SKILL.md#resume-a-publication).
Bind each attempted publication to the expected inventory and mapping,
Rules revision, the selected logical destination and release, and its own
send and readback artifacts. Keep gaps and the first unchecked action with
its owner. Do not create a second state store or infer a write authorization.

For uncertain metadata use the supported read-only catalog check for its
authorized scope or exact native GETs. For uncertain status read the
named Pipeline's `pipelineStatus`; the status CLI writes. For an uncertain
quality result read its exact case and timestamp against retained evidence.
A different run does not reopen unchanged metadata. Data Operations owns
execution evidence; Data Catalog judges semantic completeness.

### Staged resume walkthrough

Reused the [Ownership resume scope](70-data-catalog-resume.md#ownership-resume-walkthrough)
and its [checked-in quality input](../../../arks/finance/sources/sec.ownership/quality.yaml).
A private temporary record held the current revision, SHA-256 for that
input, an invented destination and mapping, and an invented run-evidence
reference. It marked the metadata send acknowledged and readback unchecked;
these were staged states, not live OpenMetadata receipts.

| Resumed evidence | First unfinished action |
| --- | --- |
| Matching inputs; staged metadata send acknowledged, readback unchecked | OpenMetadata: check read-only on the attempted revision and scope. With whole-root read authorized, use `bezalel rules catalog check --root install/rules`; use targeted GETs for uncovered dimensions. No new plan, send, or load. |
| Native confirmation also matches | Data Catalog: judge semantic completeness from retained evidence; no repeat. |
| Quality inventory input changed | Data Catalog: reopen the affected inventory and its projection before accepting native proof. |
| Destination mapping changed | OpenMetadata: qualify the changed scope; retain the logical inventory and keep old evidence with its own mapping. |
| Only run evidence changed | Data Operations: verify the changed run evidence; native metadata stays checked. |
| Readback unavailable | OpenMetadata: leave reconciliation unchecked and route access recovery to its owner; do not resend. |

All six ran offline through the existing `route_next_action` used by
`bezalel plan route`. The walkthrough compared hashes before routing; the
router selects supplied work, not proof or permissions. No local Hatchet
container was running, so the walkthrough ran directly. No catalog,
provider, store, or load operation ran.

Baseline `a341f250f`: the repository entrypoint, readback and quality
history references differed from the installed copies; the local-server
guide matched. Only repository guidance changed. Access audit: not applicable;
no role, login, grant, credential, connection or audited setting changed.
The exact semantic text moves remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
