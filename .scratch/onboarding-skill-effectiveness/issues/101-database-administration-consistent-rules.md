# database-administration: Reconcile shared rules

Type: task
Status: open
Priority: P2
Blocked by: 02, 62, 80, 100
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [database-administration](../../../skills/database-administration/SKILL.md)
Step: 2 of 6
Skill dependencies: data-governance, access-audit
Applicability: Conditional: a store change needs a standards, security, recovery or maintenance decision.

## Question

Which local instructions conflict with or duplicate authoritative rules?

## Scope and evidence

Reconcile store-owner DDL, masking, least privilege, backup retention and destructive actions with the shared rules. Do not infer that a design, grant or successful backup authorizes deployment or proves restore.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-governance: Reconcile shared rules](./62-data-governance-consistent-rules.md); [access-audit: Reconcile shared rules](./80-access-audit-consistent-rules.md); [database-administration: Define one responsibility](./100-database-administration-responsibility.md)

## Acceptance checklist

- [ ] Record each conflict or duplicate with its governing source and disposition.
- [ ] Trace one routine path and one blocked path without inferring new approval.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
