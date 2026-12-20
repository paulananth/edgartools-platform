# universal-codes: Make the entrypoint executable

Type: task
Status: open
Priority: P2
Blocked by: 03, 15, 27, 107
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 3 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

What is the shortest sufficient route through existing supported commands?

## Scope and evidence

Walk a retained authority fixture from set discovery through a version decision and pin readback. Verify supported RDM commands and route drafting, validation and consuming-rule checks to their owners.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-modeling: Make the entrypoint executable](./15-data-modeling-entrypoint.md); [data-quality: Make the entrypoint executable](./27-data-quality-entrypoint.md); [universal-codes: Reconcile shared rules](./107-universal-codes-consistent-rules.md)

## Acceptance checklist

- [ ] Verify command or procedure references and keep mandatory stop conditions in the entrypoint.
- [ ] Walk one matching case through the exact output and next owner; record unsupported operations.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
