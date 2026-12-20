# model-gateway: Specify generic verification

Type: task
Status: open
Priority: P3
Blocked by: 05, 83, 121
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [model-gateway](../../../skills/model-gateway/SKILL.md)
Step: 5 of 6
Skill dependencies: access-audit
Applicability: Conditional: an approved AutoOntology qualification depends on a model role or embedding path.

## Question

Which observable cases prove the skill’s claims through the existing shared paths?

## Scope and evidence

Propose a plain-versus-structured response check, an app-side check after stale configuration, and an embedding compatibility mismatch. Prefer offline fixtures and retain real parity as unverified until separately authorized; do not authenticate or send provider traffic.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [access-audit: Specify generic verification](./83-access-audit-generic-verification.md); [model-gateway: Make progress resumable](./121-model-gateway-resume.md)

## Acceptance checklist

- [ ] Get operator approval of the proposed Given–When–Then scenarios before writing or running new scenario tests.
- [ ] Use the smallest supported invented fixture or retained proof; report observed behavior, limits, and any separate capability gap.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
