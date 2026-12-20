# database-administration: Define one responsibility

Type: task
Status: open
Priority: P2
Blocked by: 01, 61, 79
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [database-administration](../../../skills/database-administration/SKILL.md)
Step: 1 of 6
Skill dependencies: data-governance, access-audit
Applicability: Conditional: a store change needs a standards, security, recovery or maintenance decision.

## Question

Which decisions and artifacts belong here, and which go to another owner?

## Scope and evidence

Trace a new store role, a recovery objective and a maintenance request. Separate standards and security design from store-specific provisioning, independent access audit and runtime maintenance.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-governance: Define one responsibility](./61-data-governance-responsibility.md); [access-audit: Define one responsibility](./79-access-audit-responsibility.md)

## Acceptance checklist

- [ ] Inventory the inputs, outputs, and owning handoffs against current skill and repository evidence.
- [ ] Walk the cases below; distinguish a supported decision from permission to carry it out.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
