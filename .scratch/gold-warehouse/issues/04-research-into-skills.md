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
- [x] Six notes read once, each with its disposition (2026-12-07):
  - `sec-gleif-relationship-sources`, `gleif-mdm-comparison` and `gleif-open-data-augmentation` into the new `skills/data-modeling/EXTERNAL-SOURCES.md`, linked from `SKILL.md`: what an input supports (meaning is the source's own, absence is not proof, an alias is not a second entity, a mapping is evidence, two sources keep two edges) and how an external identifier links (home key stays, evidence tiers, adjudication, gates before a link goes live); source names only under Examples.
  - `current-mdm-entity-and-domain-model`: none. It describes the retired MDM's typed registry (separate Company, Adviser and Person identities), which the rebuild replaced with profiles on a shared identity (`CONTEXT.md`); writing it would state what was.
  - `edgartools-entities-and-relationships`: none beyond one Examples line. It describes a library the platform does not depend on.
  - `new-repo-for-new-mdm`: none. A one-time repository decision, already recorded in ADR 0016.
  Tests: no-ticket citations, genericity (new file included) and the 500-line limit, 195 passed. (2026-12-06 21:41 ET)
- [ ] `company-mastering-fund-issuer`, `13f-alphabet-class-a-c` into `security-master` and `company-financials`
- [ ] `bookkeeping-per-unit-validation` into `bookkeeping`; `change-journal-decoupling-results` into `change-journal`
- [ ] `custom-parsing-inventory`, `custom-parsing-implementation-notes`, `configuration-replacement-results`, `rust-artifact-parsing`, `rust-13f-yaml-rerun`, `heavy-parse-*` into `data-platform` (READING) and `data-onboarding`
- [ ] `datakitchen-testgen-test-types` into `data-quality` (one citation exists; check the whole test-type list is there)
- [ ] `data-operations-skill-landscape` into `data-operations`; `dtcc-public-data` and `dtcc-discovery-repeat` into `data-onboarding` Examples
- [ ] `auto-ontology-api`, `openmetadata-2.0.7-upgrade`, `intel-python-install-support`, `claude-codex-runtimes` into `auto-ontology`, `openmetadata`, `data-platform` (install) and `CLAUDE.md`
- [ ] `.scratch/company-mastering/research` (109 files) and `.scratch/rebuild-priorities/research` (23 files): list each one's durable rule and its target skill first, then write
- [ ] Learning → skill: this ticket's own rule (research lands in its skill in the same PR) is in memory; add a line to `CLAUDE.md` "What belongs in this file" if the operator wants it repo-wide
