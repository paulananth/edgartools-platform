# universal-codes: Specify generic verification

Type: task
Status: open
Priority: P2
Blocked by: 05, 17, 29, 109
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 5 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

Which observable cases prove the skill’s claims through the existing shared paths?

## Scope and evidence

Propose a held-set reuse case, a new version with retained authority evidence and a compile/check case with a missing or mismatched pin. Use invented codes and keep pin validation separate from activation and reprocessing. Do not fetch a standards body or publish live.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [data-quality: Specify generic verification](./29-data-quality-generic-verification.md); [universal-codes: Make progress resumable](./109-universal-codes-resume.md)

## Acceptance checklist

- [ ] Get operator approval of the proposed Given–When–Then scenarios before writing or running new scenario tests.
- [ ] Use the smallest supported invented fixture or retained proof; report observed behavior, limits, and any separate capability gap.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
