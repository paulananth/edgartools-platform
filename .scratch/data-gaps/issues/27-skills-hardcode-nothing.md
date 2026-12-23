# Skills hardcode nothing

Operator, 2026-12-23: "Skills must not hardcode anything". A renamed table made skill text and skill scripts change:
29 lines in 17 files name a table. Starts once data-gaps 23 has merged, since both touch the same lines.

- [ ] Put the rule in the skill-writing guidance under `skills/`
- [ ] Skill text points at the file or command that holds a name
- [ ] Skill scripts read the table definitions the platform declares, never a spelled-out name
- [ ] A lint that fails when a skill spells out a table name
- [ ] Learning → skill

Status: open
