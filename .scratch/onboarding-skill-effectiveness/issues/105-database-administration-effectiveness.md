# database-administration: Measure effectiveness

Type: task
Status: open
Priority: P2
Blocked by: 06, 66, 84, 104
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [database-administration](../../../skills/database-administration/SKILL.md)
Step: 6 of 6
Skill dependencies: data-governance, access-audit
Applicability: Conditional: a store change needs a standards, security, recovery or maintenance decision.

## Question

Does the revised guidance improve outcomes over a reproducible baseline?

## Scope and evidence

Compare unchanged design, missing restore evidence and overbroad access cases. Measure ownership errors, unsupported recovery claims, redundant checks and time to a supported handoff.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-governance: Measure effectiveness](./66-data-governance-effectiveness.md); [access-audit: Measure effectiveness](./84-access-audit-effectiveness.md); [database-administration: Specify generic verification](./104-database-administration-generic-verification.md)

## Acceptance checklist

- [ ] Pin comparable baseline and revised skill copies, freeze matching packets and predeclare targets before comparison.
- [ ] Report gains, regressions, timing limits and unavailable evidence without claiming unexecuted outcomes.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
