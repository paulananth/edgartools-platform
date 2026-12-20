# model-gateway: Make progress resumable

Type: task
Status: open
Priority: P3
Blocked by: 04, 82, 120
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [model-gateway](../../../skills/model-gateway/SKILL.md)
Step: 4 of 6
Skill dependencies: access-audit
Applicability: Conditional: an approved AutoOntology qualification depends on a model role or embedding path.

## Question

What evidence permits resumption without repeating work or trusting a stale result?

## Scope and evidence

Stage a stop after configuration is prepared but before app-side verification. Bind the intended model mapping, app configuration and embedding identity to private artifact references; reopen only the checks that consumed a changed role or model.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [access-audit: Make progress resumable](./82-access-audit-resume.md); [model-gateway: Make the entrypoint executable](./120-model-gateway-entrypoint.md)

## Acceptance checklist

- [ ] Bind reusable evidence to the shared source log or existing task record and name the first unfinished action.
- [ ] Trace matching, changed, and unavailable evidence without adding another state store.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
