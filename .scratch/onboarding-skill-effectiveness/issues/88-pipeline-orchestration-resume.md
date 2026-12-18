# pipeline-orchestration: Make progress resumable

Type: task
Status: resolved
Priority: P3
Blocked by: 04, 46, 52, 58, 87
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [pipeline-orchestration](../../../skills/pipeline-orchestration/SKILL.md)
Step: 4 of 6
Skill dependencies: data-operations, bookkeeping, change-journal
Applicability: Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record configured workflow revision, schedule state, prerequisite evidence, deployment status and switch-on authorization. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-operations runs source work; bookkeeping owns execution state and change-journal owns delivery.

Start from skills/pipeline-orchestration/SKILL.md: Establish the runnable pipeline, Keep execution ownership intact, Prove and operate. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [bookkeeping: Make progress resumable](./46-bookkeeping-resume.md); [change-journal: Make progress resumable](./52-change-journal-resume.md); [data-operations: Make progress resumable](./58-data-operations-resume.md); [pipeline-orchestration: Make the entrypoint executable](./87-pipeline-orchestration-entrypoint.md)

Priority rationale: Scheduling follows a verified runnable source.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for configured workflow revision, schedule state, prerequisite evidence, deployment status and switch-on authorization. [Resume dispatch](../../../skills/pipeline-orchestration/SKILL.md#resume-dispatch) puts those boundaries in the shared record. (2026-12-18 06:25 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The [walkthrough](#staged-resume-walkthrough) routed an acknowledged deployment with no readback to the platform owner for readback, not redeployment. (2026-12-18 06:25 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Seven offline routes matched, including changed schedule and workflow, missing prerequisites, missing approval and the same frozen run. (2026-12-18 06:25 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Resume pipeline dispatch from the shared record](https://github.com/paulananth/edgartools-platform/pull/2815) opened after the offline routes, bundle validator, scoped links, skill size, timestamps and tracker checks passed. (2026-12-18 06:26 ET)
- [x] Learning → skill: [Resume dispatch](../../../skills/pipeline-orchestration/SKILL.md#resume-dispatch) treats uncertain platform state as an unchecked readback, not permission to retry deployment. Verified by the staged owner/action selection. (2026-12-18 06:25 ET)

## Answer

Use the [shared record](../../../skills/data-platform/RESUME.md#the-record)
or the existing operational task record. Bind definition revision, declared
dependencies and readiness evidence to the platform, intended timer state,
deployment and timer readback, and the operator's exact switch-on authority.
Keep the first unchecked action and its owner visible. Use references and
hashes; never copy control state or receipts into another store.

The platform owner reconciles deployment and timer state without repeating
the change. Reopen only the proof or authority affected by a change; never
reuse schedule approval across different scope. Data Operations handles
readiness, stored results and recovery of the original run at its documented
grain. Bookkeeping owns the frozen run; exact Journal receipts stay with the
Journal and the producer recovers a committed delivery.

### Staged resume walkthrough

Reuse the configured dependency shape from the [offline GLEIF walkthrough](87-pipeline-orchestration-entrypoint.md#offline-dependency-walkthrough).
The private temporary record used hashes of the current [workflow definition](../../../infra/load-pipeline/aws-run.asl.json)
and [finance load jobs](../../../arks/finance/rules/load-jobs.finance.yaml),
with an invented platform and schedule. It documented checked wiring and
prerequisites, a staged deployment acknowledgment, unchecked readback and
no switch-on approval. The acknowledgment and schedule were not live.

| Resume case | First unchecked action |
| --- | --- |
| Deployment acknowledged; readback missing | Platform owner: confirm deployed revision and timer state read-only, without retrying deployment. |
| Unchanged, completed lifecycle evidence and matching authority | Data Operations: reuse the handoff; no repeat of deployment or qualification. |
| Schedule changed | Pipeline Orchestration: reopen the affected definition and qualification; unchanged deployment evidence grants no switch-on for a new schedule. |
| Workflow definition changed | Pipeline Orchestration: reopen affected definition and qualification; preserve original run evidence. |
| Prerequisite evidence missing | Data Operations: verify the missing prerequisites; dispatch stays blocked. |
| Switch-on authority missing | Operator: keep the known disabled timer off pending an exact switch-on decision. |
| An existing frozen run needs recovery | Data Operations: recover the original run using [Bookkeeping's frozen evidence](46-bookkeeping-resume.md#staged-interruption); the [delivery owner](52-change-journal-resume.md#staged-interruption) separately recovers any committed pending intent. |

All seven cases exercised the existing `route_next_action` behind
`bezalel plan route`, with network and subprocess execution denied. The
walkthrough compares recorded identities and supplies ordered steps; the
router selects the next action, not evidence validity or authorization.
No local Hatchet container was listed, so the walkthrough ran directly.
No provider, scheduler, cloud, deployment or store action ran.

Baseline `f6c79bda5`: installed entrypoint and AWS reference matched the
repository before editing. Access audit: not applicable; no access changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
