# Every research note becomes method in its skill

Status: open
Type: task

Operator: "All the research must be on skills." Each note under `docs/research/` and `.scratch/*/research/` is read once, its
durable rule or method written into the owning skill (no dates, ticket numbers or run figures; vendor and source names only
under an "Examples" heading), and ticked here. The notes stay as the evidence. A skill's line count and the genericity,
no-ticket and guide-path tests are checked on each.

## Parts

- [x] Mastering research (industry standard for steps 1 to 4, in-market EDM products, Fencore/Rimes/Informatica guidance, rule-driven merge) into `skills/mdm-engineering/MASTERING-STANDARD.md`, linked from `SKILL.md`: genericity, no-ticket and guide-path tests, 150 passed. 2026-11-19 08:56 ET
- [x] Dimensional modeling research into `skills/data-modeling/GOLD.md` and `DIMENSIONAL.md` (ticket 03). 2026-11-19 08:56 ET
- [ ] Three earlier vendor merge-rule notes (Informatica, Ataccama and Profisee, vendor summary): check against `MASTERING-STANDARD.md`, add what it lacks
- [ ] MDM and silver boundary research (`.scratch/mdm-silver-boundary/research`: shared parse, independent mappings, pinned versions, publication manifest) into `data-modeling/GOLD.md` and `data-platform`
- [ ] `current-mdm-entity-and-domain-model`, `edgartools-entities-and-relationships`, `sec-gleif-relationship-sources`, `gleif-mdm-comparison`, `gleif-open-data-augmentation`, `new-repo-for-new-mdm` into `data-modeling` (relationships) and `security-master`
- [ ] `company-mastering-fund-issuer`, `13f-alphabet-class-a-c` into `security-master` and `company-financials`
- [ ] `bookkeeping-per-unit-validation` into `bookkeeping`; `change-journal-decoupling-results` into `change-journal`
- [ ] `custom-parsing-inventory`, `custom-parsing-implementation-notes`, `configuration-replacement-results`, `rust-artifact-parsing`, `rust-13f-yaml-rerun`, `heavy-parse-*` into `data-platform` (READING) and `data-onboarding`
- [x] `datakitchen-testgen-test-types` into `data-quality`: read the note against "Check kinds"; the method was already there (a check is a rule, the column type first, the key checks the key, values from rules, order by cost, `one_value` has no twin, the dimension in the `why`); added what it lacked, `identifier` has no TestGen twin and a column that must never hold a stand-in. The skill holds no list of the 89 types (the operator's rule that skills hold no lists replaces "check the whole list is there"; the note stays the evidence). Tests: no-ticket citations and line limit (462 lines). (2026-12-06 21:33 ET)
- [x] `data-operations-skill-landscape`: none; it argued for a repository-owned data-operations skill instead of an outside one, and that skill exists. `dtcc-public-data` and `dtcc-discovery-repeat` into `skills/data-operations/PROVIDERS.md` ("How to use it": access is not a licence, a retired service is not onboarded, aggregates are weak identity evidence); their DTCC product and directory facts are one provider's unverified, unonboarded candidates, so no row is written. (2026-12-06 21:53 ET)
- [x] `auto-ontology-api` into `skills/auto-ontology/SKILL.md`, "Query and API boundary" (agents query through MCP, REST is not read-only, ready means semantics plus a live connection, canonical in the repository); `openmetadata-2.0.7-upgrade`: none, `skills/openmetadata/LOCAL-SERVER.md` already holds the supported versions, the migrate-before-server order, the backup, the restore-to-a-clean-database rollback and the reindex; `intel-python-install-support` into `skills/data-platform/LOCAL-TESTING.md`, "Install on a host"; `claude-codex-runtimes`: none, a snapshot of PRs and path ownership the repository no longer uses (`CLAUDE.md` says no path is owned by a runtime), and the role boundaries it states are in the role skills. Tests: no-ticket, genericity, line limits. (2026-12-06 21:53 ET)
- [ ] `.scratch/company-mastering/research` (109 files) and `.scratch/rebuild-priorities/research` (23 files): list each one's durable rule and its target skill first, then write
- [ ] Learning → skill: this ticket's own rule (research lands in its skill in the same PR) is in memory; add a line to `CLAUDE.md` "What belongs in this file" if the operator wants it repo-wide
