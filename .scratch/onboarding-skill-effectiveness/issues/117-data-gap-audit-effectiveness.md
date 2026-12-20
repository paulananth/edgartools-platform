# data-gap-audit: Measure effectiveness

Type: task
Status: open
Priority: P2
Blocked by: 06, 30, 60, 116
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 6 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

Does the revised guidance improve outcomes over a reproducible baseline?

## Scope and evidence

Compare matched allowed, unknown and corroborated gap packets. Measure false gaps, missed causes, duplicate tickets and time to an evidence-backed owning handoff.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-quality: Measure effectiveness](./30-data-quality-effectiveness.md); [data-operations: Measure effectiveness](./60-data-operations-effectiveness.md); [data-gap-audit: Specify generic verification](./116-data-gap-audit-generic-verification.md)

## Acceptance checklist

- [ ] Pin comparable baseline and revised skill copies, freeze matching packets and predeclare targets before comparison.
- [ ] Report gains, regressions, timing limits and unavailable evidence without claiming unexecuted outcomes.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
