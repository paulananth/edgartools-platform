# model-gateway: Reconcile shared rules

Type: task
Status: open
Priority: P3
Blocked by: 02, 80, 118
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [model-gateway](../../../skills/model-gateway/SKILL.md)
Step: 2 of 6
Skill dependencies: access-audit
Applicability: Conditional: an approved AutoOntology qualification depends on a model role or embedding path.

## Question

Which local instructions conflict with or duplicate authoritative rules?

## Scope and evidence

Reconcile operator-only sign-in, private credentials, access scope, model-provider calls, spend and app recreation. Model checks, embedding rewrites and provider calls each retain their own authorization.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [access-audit: Reconcile shared rules](./80-access-audit-consistent-rules.md); [model-gateway: Define one responsibility](./118-model-gateway-responsibility.md)

## Acceptance checklist

- [ ] Record each conflict or duplicate with its governing source and disposition.
- [ ] Trace one routine path and one blocked path without inferring new approval.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
