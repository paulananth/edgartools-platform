# database-administration: Specify generic verification

Type: task
Status: open
Priority: P2
Blocked by: 05, 65, 83, 103
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [database-administration](../../../skills/database-administration/SKILL.md)
Step: 5 of 6
Skill dependencies: data-governance, access-audit
Applicability: Conditional: a store change needs a standards, security, recovery or maintenance decision.

## Question

Which observable cases prove the skill’s claims through the existing shared paths?

## Scope and evidence

Propose an invented least-privilege design with an independent denied-action check and a disposable restore with observed recovery bounds. Include a backup with no verified restore and a masking bypass refusal. No live grants, DDL, or restore are in scope.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-governance: Specify generic verification](./65-data-governance-generic-verification.md); [access-audit: Specify generic verification](./83-access-audit-generic-verification.md); [database-administration: Make progress resumable](./103-database-administration-resume.md)

## Acceptance checklist

- [ ] Get operator approval of the proposed Given–When–Then scenarios before writing or running new scenario tests.
- [ ] Use the smallest supported invented fixture or retained proof; report observed behavior, limits, and any separate capability gap.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
