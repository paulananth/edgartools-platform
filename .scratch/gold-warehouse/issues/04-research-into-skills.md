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
- [x] MDM and silver boundary research: the folder `.scratch/mdm-silver-boundary` is no longer in the repository, so the accepted record, `docs/adr/0016-independent-mdm-and-silver-mappings.md`, is the source read. Its durable rule (one extract, separate mappings, progress and retries, a reader change makes a new version, a separate reader allowed by exception) is in `skills/data-platform/READING.md`, "One extract, two consumers". `GOLD.md` already says Silver reaches its master by a join and stores no id (the consumer side), so it needs no change. The publication-manifest and pinned-version details have no source on `main` and stay unwritten. (2026-12-06 21:38 ET)
- [ ] `current-mdm-entity-and-domain-model`, `edgartools-entities-and-relationships`, `sec-gleif-relationship-sources`, `gleif-mdm-comparison`, `gleif-open-data-augmentation`, `new-repo-for-new-mdm` into `data-modeling` (relationships) and `security-master`
- [ ] `company-mastering-fund-issuer`, `13f-alphabet-class-a-c` into `security-master` and `company-financials`
- [ ] `bookkeeping-per-unit-validation` into `bookkeeping`; `change-journal-decoupling-results` into `change-journal`
- [ ] `custom-parsing-inventory`, `custom-parsing-implementation-notes`, `configuration-replacement-results`, `rust-artifact-parsing`, `rust-13f-yaml-rerun`, `heavy-parse-*` into `data-platform` (READING) and `data-onboarding`
- [ ] `datakitchen-testgen-test-types` into `data-quality` (one citation exists; check the whole test-type list is there)
- [ ] `data-operations-skill-landscape` into `data-operations`; `dtcc-public-data` and `dtcc-discovery-repeat` into `data-onboarding` Examples
- [ ] `auto-ontology-api`, `openmetadata-2.0.7-upgrade`, `intel-python-install-support`, `claude-codex-runtimes` into `auto-ontology`, `openmetadata`, `data-platform` (install) and `CLAUDE.md`
- [ ] `.scratch/company-mastering/research` (109 files) and `.scratch/rebuild-priorities/research` (23 files): list each one's durable rule and its target skill first, then write
- [ ] Learning → skill: this ticket's own rule (research lands in its skill in the same PR) is in memory; add a line to `CLAUDE.md` "What belongs in this file" if the operator wants it repo-wide
