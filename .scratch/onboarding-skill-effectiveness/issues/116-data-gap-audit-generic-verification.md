# data-gap-audit: Specify generic verification

Type: task
Status: open
Priority: P2
Blocked by: 05, 29, 59, 115
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-gap-audit](../../../skills/data-gap-audit/SKILL.md)
Step: 5 of 6
Skill dependencies: data-quality, data-operations
Applicability: Conditional: a loaded target needs a read-only completeness audit and an owner for each verified or suspected cause.

## Question

Which observable cases prove the skill’s claims through the existing shared paths?

## Scope and evidence

Propose an allowed gap, a missing delivery, a refused store measure and a disagreement between a question answer and independent readback. Verify grouping and routing from invented counts; no shared-store read, hosted access or model-provider call is authorized.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md); [data-operations: Specify generic verification](./59-data-operations-generic-verification.md); [data-gap-audit: Make progress resumable](./115-data-gap-audit-resume.md)

## Acceptance checklist

- [ ] Get operator approval of the proposed Given–When–Then scenarios before writing or running new scenario tests.
- [ ] Use the smallest supported invented fixture or retained proof; report observed behavior, limits, and any separate capability gap.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
