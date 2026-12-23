# Skills hardcode nothing

Operator, 2026-12-23: "Skills must not hardcode anything". A renamed table made skill text and skill scripts change:
Measured against every table the platform declares: 64 lines in 23 platform skill files and 24 in the finance
company-financials skill, some of them field names.

- [x] Put the rule in `skills/README.md` (2026-12-23 13:40 ET)
- [x] Skill text points at the file or command that holds a name; the finance grain decisions are
  `arks/finance/destination/gold-grain.md` (contract tests, 2026-12-23 13:40 ET)
- [x] Skill scripts call the platform for what they read (contract tests; reads on PostgreSQL and MySQL, 2026-12-23 13:50 ET)
- [x] `names_in_skills.py` fails when a skill names a table: a CI test, and a repo hook on each skill edit
  (`tests/architecture/test_skills_name_no_table.py`, 2026-12-23 13:50 ET)
- [x] Learning → skill: `skills/README.md`, "A skill hardcodes nothing" (2026-12-23 13:50 ET)

Status: resolved
