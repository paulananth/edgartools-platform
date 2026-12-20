# data-gap-audit: Make progress resumable

Type: task
Status: open
Priority: P2
Blocked by: 04, 28, 58, 114
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 4 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

What evidence permits resumption without repeating work or trusting a stale result?

## Scope and evidence

Stage a stop after a Rules-derived question is measured but before independently confirming the cause. Pin the expected inventory, store generation, capture coverage and artifacts; preserve proof versus hypothesis and deduplicate the resumed ticket.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-quality: Make progress resumable](./28-data-quality-resume.md); [data-operations: Make progress resumable](./58-data-operations-resume.md); [data-gap-audit: Make the entrypoint executable](./114-data-gap-audit-entrypoint.md)

## Acceptance checklist

- [ ] Bind reusable evidence to the shared source log or existing task record and name the first unfinished action.
- [ ] Trace matching, changed, and unavailable evidence without adding another state store.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
