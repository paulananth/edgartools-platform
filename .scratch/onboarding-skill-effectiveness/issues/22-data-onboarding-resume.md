# data-onboarding: Make progress resumable

Type: task
Status: resolved
Priority: P0
Blocked by: 04, 16, 21, 28
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 4 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record each part's model, rules digest, generated artifacts, completed checks, missing inputs and next owning skill. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: bookkeeping for execution and data-operations for the local proof and operational handoff.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-modeling: Make progress resumable](./16-data-modeling-resume.md); [data-onboarding: Make the entrypoint executable](./21-data-onboarding-entrypoint.md); [data-quality: Make progress resumable](./28-data-quality-resume.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify reuse, invalidation, blocking and owner handoffs per part and target in [Resume an onboarding part](../../../skills/data-onboarding/HANDOFF.md#resume-an-onboarding-part); verified the guide against the shared record and checked its links. (2026-12-09 06:04 ET)
- [x] Resume the staged interruption at the first unchecked action; the scoped Ownership workbook check exited 0. (2026-12-09 06:04 ET)
- [x] Compare the staged artifact SHA-256 values: all five current files matched, but the prior workbook did not. The walkthrough shows the resulting reuse and invalidation, without a new load. (2026-12-09 06:04 ET)
- [x] Publish the scoped change in [PR #2524](https://github.com/paulananth/edgartools-platform/pull/2524), backed by the focused checks under [Validation](#validation). (2026-12-09 06:05 ET)
- [x] Learning → skill: [Resume an onboarding part](../../../skills/data-onboarding/HANDOFF.md#resume-an-onboarding-part) keeps ordered actions with their inputs and evidence; reopen only the dependent work and send it to the owner. Verified by the staged walkthrough. (2026-12-09 06:04 ET)

## Answer

[The log](../../../skills/data-onboarding/SKILL.md#the-log) routes returning readers to the existing Data Platform [`## Resume` record](../../../skills/data-platform/RESUME.md#the-record). [Resume an onboarding part](../../../skills/data-onboarding/HANDOFF.md#resume-an-onboarding-part) says which evidence to attach to each part and target, how to find the first unfinished action, and what makes a check stale or blocked. The shared record identifies the actual configuration path (`sources/` beside `rules/`) and the relevant rule dependencies. It names the current owner rather than limiting who can receive a handoff.

The baseline is `23a250363` on `origin/main`, with blockers 04, 16, 21 and 28 resolved. The installed `data-onboarding` alias links to the main checkout and its entrypoint matched the baseline. Neither that checkout nor any store was modified. The existing handoff guide holds the part-specific detail; no new state file or runtime resume mechanism is introduced.

## Staged walkthrough

Stage an interruption at **metadata, workbook check** using [`sec.ownership`](../../onboarding/sec.ownership/onboarding-log.md) as a configuration example. In the staged record, approved findings and the accepted model, execution configuration and scoped Rules check are complete; the reviewed workbook exists but its consistency check is unchecked. The retained source log is not a claim that this staged record existed or that those approvals were checked here.

| Resume evidence | First unfinished action and owner |
|---|---|
| Matching checked configuration and [`MAPPING.xlsx`](../../../sources/sec.ownership/MAPPING.xlsx) | **Data Onboarding: `edgar-warehouse rules mapdoc check --only sec.ownership`.** Skip profiling, modeling, configuration, workbook generation and the scoped Rules check. After the workbook check, resume at any unchecked registration readback; only then hand the evidence to Data Operations for local proof. |
| Workbook bytes differ from the recorded artifact but the Rules-check inputs still match | **Data Onboarding: reconcile the workbook and its review.** The saved check and review cannot qualify the changed workbook. Repeat only the dependent checks after reconciliation; retain independent checked configuration. |
| A new capture is selected, or the former capture is missing or changed in place | A new delivery reopens only the evidence that consumed the former capture, including local proof and replay. Data Operations takes the qualified input for that proof. Missing or damaged retained capture blocks dependent work; do not start a run to recreate evidence. |
| The part is missing execution configuration, or already has an in-flight proof | Send the target and worker profiles to **Bookkeeping** for missing execution configuration. For an in-flight proof send the existing run ID to **Data Operations**; do not submit another run. |

The checkout's source, quality, two Silver specs and workbook matched SHA-256 values from `23a250363`. As an independent workbook change in the staged record, bytes retained at `6aca3edbf^` did not match the recorded workbook digest. The selected next action, `rules mapdoc check --only sec.ownership`, exited 0 with current bytes. No profiling, mapping, regeneration, registration or load was run. The capture and routing branches are document traces, not an automated resume test.

## Validation

- 198 genericity and skill-text checks; 15 bundle, ownership and CLI checks.
- Edited guide and ticket links and anchors resolved; `git diff --check` passed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
