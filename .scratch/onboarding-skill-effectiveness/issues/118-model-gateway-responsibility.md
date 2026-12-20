# model-gateway: Define one responsibility

Type: task
Status: open
Priority: P3
Blocked by: 01, 79
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [model-gateway](../../../skills/model-gateway/SKILL.md)
Step: 1 of 6
Skill dependencies: access-audit
Applicability: Conditional: an approved AutoOntology qualification depends on a model role or embedding path.

## Question

Which decisions and artifacts belong here, and which go to another owner?

## Scope and evidence

Trace a chat-role change, a failed structured answer and a stored embedding mismatch. Separate model serving and compatibility readback from app administration, semantic-layer compilation and the operator’s authentication steps.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [access-audit: Define one responsibility](./79-access-audit-responsibility.md)

## Acceptance checklist

- [ ] Inventory the inputs, outputs, and owning handoffs against current skill and repository evidence.
- [ ] Walk the cases below; distinguish a supported decision from permission to carry it out.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
