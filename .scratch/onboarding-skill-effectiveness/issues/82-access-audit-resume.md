# access-audit: Make progress resumable

Type: task
Status: resolved
Priority: P1
Blocked by: 04, 81
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [access-audit](../../../skills/access-audit/SKILL.md)
Step: 4 of 6
Skill dependencies: data-platform
Applicability: Review the skill or access changes being finalized; run only applicable read-only platform checks.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record audit scope and evidence date, tested objectives, accepted or open findings and pending read-only rechecks. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: the owning operations skill handles authorized remediation, then access-audit rechecks.

Start from skills/access-audit/SKILL.md: Hard stops, Objectives, The gate before finalising a skill role or login. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [access-audit: Make the entrypoint executable](./81-access-audit-entrypoint.md)

Priority rationale: Independent access evidence is cross-cutting; remediation is separate.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for audit scope and evidence date, tested objectives, accepted or open findings and pending read-only rechecks. Verified by review of [Resume an audit](../../../skills/access-audit/SKILL.md#resume-an-audit): it defines the common task record, recorded fields, review-window reuse, scope/revision invalidation, missing/stale-evidence blocks, accepted/open finding records and the remediation-to-recheck handoff. (2026-11-20 20:10 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. Verified by the staged-interruption example in [Resume an audit](../../../skills/access-audit/SKILL.md#examples-staged-interruption): the first action is Data Operations' authorized remediation; after it records completion, access-audit performs the pending CST read-only recheck. This is a documented walkthrough, not an execution test. (2026-11-20 20:10 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Verified by reviewing the reuse/invalidate/block rules and both changed-setting and unchanged-input branches in the staged-interruption example. This demonstrates the written procedure only; no runtime enforcer or behavior test was added. (2026-11-20 20:10 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Closeout PR](https://github.com/paulananth/edgartools-platform/pull/2675) links the merged guidance; local links, checklist, timestamps and whitespace checked. (2026-12-14 06:47 ET)
- [x] Learning → skill: a resume record keeps audit scope, dated evidence, completed objectives and pending owner handoffs together; unchanged in-window results are reused, changed scope or logic reopens affected results, and stale or incomplete evidence blocks. Recorded and verified in [Resume an audit](../../../skills/access-audit/SKILL.md#resume-an-audit). (2026-11-20 20:10 ET)

## Answer

Another session resumes an audit from the `## Resume` section of the existing onboarding log or task record. The record names
the scope, assessed objectives, evidence date and revision, artifact paths and hashes, result and finding status, owners, and
pending read-only rechecks. Results are reused only for unchanged scope and inputs within the task's recorded review window;
changed principals, settings or audit logic reopen affected results. Missing, mismatched or out-of-window evidence blocks
resumption. The owning operations skill handles authorized remediation, then access-audit performs the pending recheck.

## Publication

The [access-audit resume guidance](https://github.com/paulananth/edgartools-platform/pull/1991)
is merged and present on the closeout baseline `360f7935c`. Both
prerequisites are resolved. The installed Access Audit entrypoint and
shared Resume guide differ from the repository copies; the walkthrough
uses the repository guidance. This closeout records the existing decision
without changing the skill, its installation or any audit adapter.

## Trace

The current [staged interruption example](../../../skills/access-audit/SKILL.md#examples-staged-interruption)
was checked against the [shared Resume rules](../../../skills/data-platform/RESUME.md#resume).
These are document walkthroughs, not live audit results.

| Evidence | First unfinished action |
| --- | --- |
| Matching scope, revision, hashes and review window; CST remediation is unchecked. | Data Operations handles the authorized remediation. Reuse the verified CHG and IND evidence, and leave CST open. |
| The remediation owner's completion is recorded. | Access Audit performs the pending read-only CST recheck. Owner completion is not a PASS. |
| The setting or adapter revision changes. | Reopen the affected result and route fresh read-only evidence to Access Audit. Keep unaffected proof. |
| The artifact is missing, hash-mismatched or outside the review window. | Stop the dependent action, name the missing evidence and its owner, and leave it unchecked. |

The original implementation recorded 144 documentation checks. The
closeout checks the current repository links, checklist and scope; it
does not re-run those retired unit-test paths or grade a platform.

## Completion evidence

Access audit gate: not applicable. This tracker closeout changes no role,
login, grant, credential, connection or audited setting. No live audit,
remediation or acceptance of risk was performed.

Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition,
not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
