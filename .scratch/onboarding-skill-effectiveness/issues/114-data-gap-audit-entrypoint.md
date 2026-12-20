# data-gap-audit: Make the entrypoint executable

Type: task
Status: open
Priority: P2
Blocked by: 03, 27, 57, 113
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 3 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

What is the shortest sufficient route through existing supported commands?

## Scope and evidence

Walk an invented case from measure-only output to exact stored comparison and the owning cause ticket. Check supported options and stop on missing capture scope, unverified readback or unavailable question access.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-quality: Make the entrypoint executable](./27-data-quality-entrypoint.md); [data-operations: Make the entrypoint executable](./57-data-operations-entrypoint.md); [data-gap-audit: Reconcile shared rules](./113-data-gap-audit-consistent-rules.md)

## Acceptance checklist

- [ ] Verify command or procedure references and keep mandatory stop conditions in the entrypoint.
- [ ] Walk one matching case through the exact output and next owner; record unsupported operations.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
