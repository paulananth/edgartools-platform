# universal-codes: Define one responsibility

Type: task
Status: open
Priority: P2
Blocked by: 01, 13, 25
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 1 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

Which decisions and artifacts belong here, and which go to another owner?

## Scope and evidence

Trace discovery of an already-held standard and a proposed new set. Separate authority, duplicate recognition and the RDM pin from source-derived code lists, business modeling, and the rule that consumes it.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-modeling: Define one responsibility](./13-data-modeling-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md)

## Acceptance checklist

- [ ] Inventory the inputs, outputs, and owning handoffs against current skill and repository evidence.
- [ ] Walk the cases below; distinguish a supported decision from permission to carry it out.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
