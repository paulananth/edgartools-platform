# data-gap-audit: Define one responsibility

Type: task
Status: open
Priority: P2
Blocked by: 01, 25, 55
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 1 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

Which decisions and artifacts belong here, and which go to another owner?

## Scope and evidence

Trace an unexplained count, an allowed gap and a missing capture. Separate audit and one ticket per cause from the owners who fix captures, checks, configuration, semantic views or engine behavior.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md); [data-operations: Define one responsibility](./55-data-operations-responsibility.md)

## Acceptance checklist

- [ ] Inventory the inputs, outputs, and owning handoffs against current skill and repository evidence.
- [ ] Walk the cases below; distinguish a supported decision from permission to carry it out.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
