# universal-codes: Make progress resumable

Type: task
Status: open
Priority: P2
Blocked by: 04, 16, 28, 108
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 4 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

What evidence permits resumption without repeating work or trusting a stale result?

## Scope and evidence

Stage a stop after draft validation but before pin verification. Record the retained authority artifact, version, code-set identity, digest, consumer and unchecked action. Reopen downstream evidence only when the referenced inputs change.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-modeling: Make progress resumable](./16-data-modeling-resume.md); [data-quality: Make progress resumable](./28-data-quality-resume.md); [universal-codes: Make the entrypoint executable](./108-universal-codes-entrypoint.md)

## Acceptance checklist

- [ ] Bind reusable evidence to the shared source log or existing task record and name the first unfinished action.
- [ ] Trace matching, changed, and unavailable evidence without adding another state store.
- [ ] Publish the scoped evidence in its own branch and PR and run the affected checks.
- [ ] Learning → skill: name the verified lesson and its owning section, or record none.
