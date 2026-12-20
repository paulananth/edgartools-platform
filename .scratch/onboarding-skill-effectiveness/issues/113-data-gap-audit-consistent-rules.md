# data-gap-audit: Reconcile shared rules

Type: task
Status: open
Priority: P2
Blocked by: 02, 26, 56, 112
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 2 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

Which local instructions conflict with or duplicate authoritative rules?

## Scope and evidence

Reconcile read-only store and capture access, AutoOntology and model-call permission, public counts-only evidence and fix authorization. An unavailable measure is unknown, not zero; an audit does not authorize a fix.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md); [data-operations: Reconcile shared rules](./56-data-operations-consistent-rules.md); [data-gap-audit: Define one responsibility](./112-data-gap-audit-responsibility.md)

## Acceptance checklist

- [ ] Record each conflict or duplicate with its governing source and disposition.
- [ ] Trace one routine path and one blocked path without inferring new approval.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
