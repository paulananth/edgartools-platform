# data-governance: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 16, 63
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-governance](../../../skills/data-governance/SKILL.md)
Step: 4 of 6
Skill dependencies: data-modeling
Applicability: Every source's governed outputs and lineage claims.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record governed graph version, source and output inventory, evidence references and missing or unverified edges. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-catalog for business presentation and a destination-specific skill for publication.

Start from skills/data-governance/SKILL.md: What is governed, Completion; LINEAGE.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-modeling: Make progress resumable](./16-data-modeling-resume.md); [data-governance: Make the entrypoint executable](./63-data-governance-entrypoint.md)

Priority rationale: Governed output and lineage meaning precede catalog presentation.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for governed graph version, source and output inventory, evidence references and missing or unverified edges. Verified by tracing each field to [the governance resume rules](../../../skills/data-governance/LINEAGE.md#resume-the-governed-graph) and the existing shared `Phase` and `Next action` fields. (2026-12-10 06:50 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. Verified by the matching-ref case in [the document walkthrough](#document-walkthrough). (2026-12-10 06:50 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Verified by following the changed-ref and blocked cases in [the document walkthrough](#document-walkthrough) and identifying the unaffected evidence in each. (2026-12-10 06:50 ET)
- [x] Publish the resume guidance in [PR #2549](https://github.com/paulananth/edgartools-platform/pull/2549). Link and staged identity validation and 205 focused checks passed. (2026-12-10 07:15 ET)
- [x] Learning → skill: [Resume the governed graph](../../../skills/data-governance/LINEAGE.md#resume-the-governed-graph) records configured intent, verified execution and native readback separately, so a changed reference reopens only claims that used it. Verified by the distinct `Phase` references and their scoped resume actions. (2026-12-10 06:50 ET)

## Answer

Use the existing source log's [Resume record](../../../skills/data-platform/RESUME.md#the-record).
The [governance entrypoint](../../../skills/data-governance/SKILL.md#start-here-trace-one-configured-target)
resumes the identified graph version and reuses matching evidence by claim.
The branch baseline is `origin/main` at `ddff2dea6`; the installed
`data-governance` entrypoint matches that baseline byte for byte. Prerequisites
[04](./04-data-platform-resume.md), [16](./16-data-modeling-resume.md) and
[63](./63-data-governance-entrypoint.md) are resolved on that baseline.

## Document walkthrough

Stage a stop after the neutral graph is traced but before it is handed off.
Use the retained [SEC Company mastering trace](./63-data-governance-entrypoint.md#trace)
and [lineage example](../../../skills/data-governance/LINEAGE.md#examples).
The `commit:path` references below identify the retained documents; the source
log records artifact paths and SHA-256 as specified by the resume guide.

- **Phase:** Data Governance, `sec.company/mastering`. Graph reference:
  `ddff2dea6:skills/data-governance/LINEAGE.md`, **Examples**, SEC Company
  mastering. Source inventory: SEC submissions and ticker reference, with SEC
  submissions and the GLEIF Golden Copy feeding the Name Matching control.
  Output inventory: prepared company dataset, Company master and Change
  Journal; the supported domain and product stay on the intended path.
  Configuration references include `ddff2dea6:sources/sec.company/source.yaml`,
  `ddff2dea6:sources/sec.company/combine-name-count-captured.yaml` and
  `ddff2dea6:sources/sec.company/quality.yaml`.
- **Evidence and gaps:** The configured path and its declared checks are
  traced. No selected delivery manifest or verified run ID is cited by ticket
  63; completion of prepare → merge → Company master and Change Journal
  recording is unverified. No publication or native readback reference is
  cited; the destination's stored edges are unverified. Both gaps stay explicit.
- **Next action:** [Data Catalog](../../../skills/data-catalog/SKILL.md) —
  hand off the `sec.company/mastering` neutral graph and both named gaps for
  business presentation. This is the first unchecked item. If observed
  completion is needed, the run-evidence gap goes to [Data Operations](../../../skills/data-operations/SKILL.md);
  native publication and readback belong to the selected destination skill.

| Resume condition | First action and evidence carried forward |
|---|---|
| The graph and configuration references match. | Take the recorded Data Catalog handoff for `sec.company/mastering`. Reuse the source/control inventory, declared steps and checks, and intended output path; no trace is repeated and neither evidence gap is checked off. |
| Only the selected `sources/sec.company/quality.yaml` SHA-256 differs from its recorded identity. | Data Governance first identifies the configured steps whose checks use that quality configuration. Reopen those check and output edges and their dependent handoff, not the unchanged source/control inventory or combine path. Keep the prior graph reference as evidence of its own definition, not proof of the changed edges. No run or readback proof is available to carry forward for either version. |
| The saved graph artifact required by the handoff cannot be found. | Block the handoff and send the missing graph version and path to Data Governance; keep the Data Catalog action unchecked. The source and quality configuration references still support the intended inputs and checks, but cannot stand in for the missing graph. |
| Observed execution or destination state is requested without the corresponding reference. | Block only that claim: Data Operations must supply verified execution evidence; the selected destination skill must supply native readback for stored edges. The traced neutral graph remains available to Data Catalog, with both gaps named. |

This walkthrough reads retained documents only. It does not record a new
source run, destination publication, API readback or Playwright observation.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
