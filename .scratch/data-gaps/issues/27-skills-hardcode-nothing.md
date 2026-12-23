# Skills hardcode nothing

Operator, 2026-12-23: "Skills must not hardcode anything". A renamed table made skill text and skill scripts change:
Measured against every table the platform declares: 64 lines in 23 platform skill files and 24 in the finance
company-financials skill, some of them field names.

- [x] Put the rule in `skills/README.md` (2026-12-23 13:40 ET)
- [x] Skill text points at the file or command that holds a name; the finance grain decisions are
  `arks/finance/destination/gold-grain.md` (contract tests, 2026-12-23 13:40 ET)
- [ ] Skill scripts read the table definitions the platform declares, never a spelled-out name
- [ ] A lint that fails when a skill spells out a table name
- [ ] Learning → skill

Status: open
