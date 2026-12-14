# data-catalog: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 22, 28, 64, 69
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 4 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record expected asset inventory, business definitions, destination selection and publication versus reconciliation status. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: openmetadata or another destination skill owns API mechanics and readback.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-onboarding: Make progress resumable](./22-data-onboarding-resume.md); [data-quality: Make progress resumable](./28-data-quality-resume.md); [data-governance: Make progress resumable](./64-data-governance-resume.md); [data-catalog: Make the entrypoint executable](./69-data-catalog-entrypoint.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for expected asset inventory, business definitions, destination selection and publication versus reconciliation status. [Resume a publication](../../../skills/data-catalog/SKILL.md#resume-a-publication) ties each claim to its scope and evidence in the shared source log. (2026-12-13 20:36 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The [walkthrough](#ownership-resume-walkthrough) selected OpenMetadata readback after the staged send. (2026-12-13 20:36 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. The same walkthrough checked the unchanged route, a changed quality input and a changed destination mapping. (2026-12-13 20:36 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2664); three offline routes and local link, skill-size, checklist, timestamp and whitespace checks passed. (2026-12-13 20:37 ET)
- [x] Learning → skill: [Resume a publication](../../../skills/data-catalog/SKILL.md#resume-a-publication) sends an unconfirmed or uncertain send to the destination's readback before considering any resend. Verified by the staged walkthrough. (2026-12-13 20:36 ET)

## Answer

Reuse Data Platform's [single Resume record](../../../skills/data-platform/RESUME.md#the-record)
in the existing source log. Catalog `Phase` references the scoped logical
inventory and definitions, their configuration and governed evidence,
the selected destination identity and mapping, and separate plan, send
and native readback artifacts. Each completed item supplies the scope and
hashes it depended on. Record the first unfinished action with its owner.
A sent projection is not a confirmed one.

When the business inputs differ, reopen the affected inventory and its
dependent projection. When only the destination or its mapping changes,
retain the unchanged inventory and reopen native qualification and
reconciliation. Block on a missing required artifact, unknown destination
state that cannot be read, or missing authority for the next action. Keep
the unfinished item and its owner visible. Plan, proof and resume do not
grant approval to write.

### Ownership resume walkthrough

Stage a stop using [the Ownership plan](69-data-catalog-entrypoint.md#ownership-walkthrough)
and [the prior metadata trace](67-data-catalog-responsibility.md#ownership-trace)
as scope references. The fixture assumes a reviewed inventory and an
acknowledged send to an invented local OpenMetadata 2.0.7 destination.
This send is staged, not a retained live receipt. Its independent
readback is unchecked. The logical scope contains the Person
reporting-owner dataset, Company issuer master, `EMPLOYED_BY` type,
`legal_name_present` definition and the Silver and Journal output paths.
The proof used the checked-in [quality configuration](../../../arks/finance/sources/sec.ownership/quality.yaml)
as the input reference (SHA-256 `3a38c7df9b7c…`) and a staged destination
mapping (SHA-256 `9fc4d4608c5d…`).

| Evidence at resume | First unfinished action and what is carried forward |
| --- | --- |
| Quality input and destination mapping match. Inventory, qualification and send are checked. | **OpenMetadata:** read back the sent Ownership scope. Carry the inventory, plan, qualification and send. Skip all three completed stages; do not resend or claim readback. |
| The quality input bytes differ in the fixture. | **Data Catalog:** reopen the affected inventory and plan. The old case evidence cannot confirm the changed definition; retain the independent, unchanged metadata and its proof. |
| Only the destination mapping differs in the fixture. | **OpenMetadata:** qualify the changed projection. Carry the logical inventory and its approved meaning. The earlier send and readback apply only to their own mapping. |
| The saved inventory is missing, or readback for the sent scope is unavailable. | Document-only trace: the missing inventory blocks the dependent handoff at Data Catalog; unavailable native readback leaves reconciliation unchecked with OpenMetadata. Neither is authority to resend. |

Loopback Hatchet run `5b9ef551-3c1c-4c09-b6ad-46469016df81` compared
actual SHA-256 inputs and ran `bezalel plan route --request -` for the
first three rows via the repository's console entrypoint. All three
routes matched. The CLI selects one owner and action from supplied
ordered evidence; it does not authenticate a receipt or perform the
action. Network access was denied in the CLI processes. No catalog or
source operation ran, no source bytes changed, and there is no separate
catalog state store.

Repository baseline `f1b99b644`; the installed entrypoint and portability
reference differ and the model reference matches. The exact business
meaning moves remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).
Access audit: not applicable; no role, login, grant, credential,
connection or audited setting changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
