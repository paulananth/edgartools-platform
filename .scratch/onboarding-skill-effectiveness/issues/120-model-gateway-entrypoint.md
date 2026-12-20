# model-gateway: Make the entrypoint executable

Type: task
Status: open
Priority: P3
Blocked by: 03, 81, 119
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [model-gateway](../../../skills/model-gateway/SKILL.md)
Step: 3 of 6
Skill dependencies: access-audit
Applicability: Conditional: an approved AutoOntology qualification depends on a model role or embedding path.

## Question

What is the shortest sufficient route through existing supported commands?

## Scope and evidence

Walk an invented app-role handoff through supported gateway or embedding checks. Identify the required host and app-side outputs separately; stop before sign-in, key change, live model call or app recreation without applicable authorization.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [access-audit: Make the entrypoint executable](./81-access-audit-entrypoint.md); [model-gateway: Reconcile shared rules](./119-model-gateway-consistent-rules.md)

## Acceptance checklist

- [ ] Verify command or procedure references and keep mandatory stop conditions in the entrypoint.
- [ ] Walk one matching case through the exact output and next owner; record unsupported operations.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
