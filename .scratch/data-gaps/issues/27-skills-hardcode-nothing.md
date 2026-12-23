# Skills hardcode nothing

Operator, 2026-12-23: "Skills must not hardcode anything". A renamed table made skill text and skill scripts change:
Measured against every table the platform declares: 64 lines in 23 platform skill files and 24 in the finance
company-financials skill, some of them field names.

- [x] Put the rule in `skills/README.md` (2026-12-23 13:40 ET)
- [x] Skill text points at the file or command that holds a name; the finance grain decisions are
  `arks/finance/destination/gold-grain.finance.md` (contract tests, 2026-12-23 13:40 ET)
- [x] Skill scripts call the platform for what they read (contract tests; reads tested on PostgreSQL and, where the table exists, MySQL, 2026-12-23 13:50 ET)
- [x] `names_in_skills.py` fails when a skill names a table: a CI test, and a repo hook on each skill edit
  (`tests/architecture/test_skills_name_no_table.py`, 2026-12-23 13:50 ET)
- [x] Review fixes: the check reads the shared silver specs and lower-case SQL, which found 17 more uses; broken
  sentences, one pointer and the readiness connection timeout (architecture, contract and storage tests, 2026-12-23 13:59 ET)
- [x] The check finds a schema-qualified table, a count of schemas, stores, databases, line items or code sets, and a
  source's dotted name outside an ark's own skills; the found lines are reworded and the finance provider rows are
  `arks/finance/destination/providers.finance.md` (`tests/architecture/test_skills_name_no_table.py`, 2026-12-23 14:15 ET)
- [x] Store names (mdm, silver) are business words and are not looked for, as `skills/README.md` says (2026-12-23, follows from the rule and `CONTEXT.md`)
- [ ] ~~Schema names, lists and counts written in skills~~ lists and other counts deferred to review: no mechanical check
  tells them from ordinary prose
- [x] Learning → skill: `skills/README.md`, "A skill hardcodes nothing" (2026-12-23 13:50 ET)

Status: resolved
