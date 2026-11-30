# A testing skill holds the testing rules: never copy files without a check

Status: resolved
Type: task

Operator, 2026-11-30: "why are you keep copying files you already did this once make it a rule to not copy without check
put it in a skill specially testing skill and remove historical refrences".

Each load task started on AWS copied every capture onto its disk, which ends with the task; a test run started to prove
planning paid that copy again, though the same plan had already passed.

## Checklist
- [x] The rule "never copy without a check" in a testing skill, `skills/testing/SKILL.md` (2026-11-30 07:37 ET).
- [x] The testing guide moves into that skill, once, with its dates, ticket numbers and incident notes removed: `git mv`; a search of the skill for dates and ticket numbers finds none (2026-11-30 07:37 ET).
- [x] CLAUDE.md and AGENTS.md point at the skill; the ownership table and the skills index list it: skill and guide tests pass (2026-11-30 07:37 ET).
- [x] Learning → skill: `skills/testing/SKILL.md`, "Never copy without a check".
