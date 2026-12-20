# database-administration: Make progress resumable

Type: task
Status: open
Priority: P2
Blocked by: 04, 64, 82, 102
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [database-administration](../../../skills/database-administration/SKILL.md)
Step: 4 of 6
Skill dependencies: data-governance, access-audit
Applicability: Conditional: a store change needs a standards, security, recovery or maintenance decision.

## Question

What evidence permits resumption without repeating work or trusting a stale result?

## Scope and evidence

Stage a stop after checking a backup or grant plan, before restore or independent audit. Track store identity, generation, scope, backup artifact, agreed recovery targets and remaining verification.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-governance: Make progress resumable](./64-data-governance-resume.md); [access-audit: Make progress resumable](./82-access-audit-resume.md); [database-administration: Make the entrypoint executable](./102-database-administration-entrypoint.md)

## Acceptance checklist

- [ ] Bind reusable evidence to the shared source log or existing task record and name the first unfinished action.
- [ ] Trace matching, changed, and unavailable evidence without adding another state store.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
