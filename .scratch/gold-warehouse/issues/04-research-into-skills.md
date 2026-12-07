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
- [x] Three earlier vendor merge-rule notes (Informatica, Ataccama and Profisee, vendor summary) checked against `MASTERING-STANDARD.md`; added what it lacked: candidate recall, a missing identifier is no conflict, review confidence never decides grouping, quality before priority, field groups, missing vs clear vs retract, override lifecycle, which reversal, a scoped match exclusion, published-id stability; vendor facts only under Examples. Tests: no-ticket, genericity, guide path. (2026-12-06 21:37 ET)
- [x] MDM and silver boundary research: the folder `.scratch/mdm-silver-boundary` is no longer in the repository, so the accepted record, `docs/adr/0016-independent-mdm-and-silver-mappings.md`, is the source read. Its durable rule that holds in the repository today (one reader, separate MDM and Silver mappings, a mapping change reruns only its consumer) is in `skills/data-platform/READING.md`, "One extract, two consumers". `GOLD.md` already says Silver reaches its master by a join and stores no id (the consumer side), so it needs no change. The ADR's other points (separate progress and retries, parsed versions kept within retention, the proof on one source first) are a design not yet shown in the repository, and the publication-manifest and pinned-version details have no source on `main`; none of them is written as fact. (2026-12-06 21:38 ET)
- [ ] `current-mdm-entity-and-domain-model`, `edgartools-entities-and-relationships`, `sec-gleif-relationship-sources`, `gleif-mdm-comparison`, `gleif-open-data-augmentation`, `new-repo-for-new-mdm` into `data-modeling` (relationships) and `security-master`
- [x] `13f-alphabet-class-a-c` and `company-mastering-fund-issuer` into `skills/security-master/SKILL.md` ("Share classes" and the new "The issuer is a Company, never a string"): each class is its own Security by CUSIP, titles and issuer strings never key one, an option is another instrument, a trust is not its sponsor and the sponsor link is a decision. `company-financials` holds nothing of either note, so it is unchanged. The skill is exempt from the genericity test by the operator's ruling; no-ticket citation and line-limit tests pass. (2026-12-06 21:41 ET)
- [ ] `bookkeeping-per-unit-validation` into `bookkeeping`; `change-journal-decoupling-results` into `change-journal`
- [ ] `custom-parsing-inventory`, `custom-parsing-implementation-notes`, `configuration-replacement-results`, `rust-artifact-parsing`, `rust-13f-yaml-rerun`, `heavy-parse-*` into `data-platform` (READING) and `data-onboarding`
- [x] `datakitchen-testgen-test-types` into `data-quality`: read the note against "Check kinds"; the method was already there (a check is a rule, the column type first, the key checks the key, values from rules, order by cost, `one_value` has no twin, the dimension in the `why`); added what it lacked, `identifier` has no TestGen twin and a column that must never hold a stand-in. The skill holds no list of the 89 types (the operator's rule that skills hold no lists replaces "check the whole list is there"; the note stays the evidence). Tests: no-ticket citations and line limit (462 lines). (2026-12-06 21:33 ET)
- [ ] `data-operations-skill-landscape` into `data-operations`; `dtcc-public-data` and `dtcc-discovery-repeat` into `data-onboarding` Examples
- [ ] `auto-ontology-api`, `openmetadata-2.0.7-upgrade`, `intel-python-install-support`, `claude-codex-runtimes` into `auto-ontology`, `openmetadata`, `data-platform` (install) and `CLAUDE.md`
- [ ] `.scratch/company-mastering/research` (109 files) and `.scratch/rebuild-priorities/research` (23 files): list each one's durable rule and its target skill first, then write
- [ ] Learning → skill: this ticket's own rule (research lands in its skill in the same PR) is in memory; add a line to `CLAUDE.md` "What belongs in this file" if the operator wants it repo-wide
