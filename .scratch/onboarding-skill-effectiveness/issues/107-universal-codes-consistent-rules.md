# universal-codes: Reconcile shared rules

Type: task
Status: open
Priority: P2
Blocked by: 02, 14, 26, 106
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 2 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

Which local instructions conflict with or duplicate authoritative rules?

## Scope and evidence

Reconcile provider-request permission, authority and license checks, configuration-only changes and publication with the existing RDM and approval paths. A found list or draft proves no publication or switch-on.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-modeling: Reconcile shared rules](./14-data-modeling-consistent-rules.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md); [universal-codes: Define one responsibility](./106-universal-codes-responsibility.md)

## Acceptance checklist

- [ ] Record each conflict or duplicate with its governing source and disposition.
- [ ] Trace one routine path and one blocked path without inferring new approval.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
