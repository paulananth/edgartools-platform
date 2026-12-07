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
- [ ] `data-operations-skill-landscape` into `data-operations`; `dtcc-public-data` and `dtcc-discovery-repeat` into `data-onboarding` Examples
- [ ] `auto-ontology-api`, `openmetadata-2.0.7-upgrade`, `intel-python-install-support`, `claude-codex-runtimes` into `auto-ontology`, `openmetadata`, `data-platform` (install) and `CLAUDE.md`
- [x] `.scratch/company-mastering/research` (109 files) and `.scratch/rebuild-priorities/research` (23 files) listed with each note's durable rule and target, then written (2026-12-06 21:58 ET). Of the 132 files, 11 are notes; the other 121 are scripts, samples, hashes and measurements, which are the evidence and hold no rule.
  - `08-labelling-standard`, `08-draft-rule`, `08-sec-lei-and-gleif-sec-authority`, `12-sec-company-classification-proof`, `19-lei-matching-at-lower-priority`, `21-priority-matching` into the new `skills/mdm-engineering/QUALIFYING-RULES.md`, linked from `MASTERING-STANDARD.md`: fresh draw and frozen labels, an adversarial fixture, the lower bound and each rung proved on its own links, evidence for a legal entity (kept form, shared addresses, uniqueness both ways), a cascade hides conflicts, a stated foreign identifier is a claim. The names of the sources are under Examples.
  - `01-02-challenge`, `03-04-challenge`, `legacy-mdm-relevance`: none. One-time reviews of tickets 01 to 04 against the code of the time and of the retired legacy MDM; they record verdicts on that code, not method, and a rule that states what was is refused by `CLAUDE.md`.
  - `63-guide-inventory`: none. A one-time proposal for the operator to review; the standing rule is `CLAUDE.md` "What belongs in this file".
  - `149-174-registration-and-final-prospectus`: none for a skill. It records two SEC forms' contents and counts on the captured pages, which belong to those sources' own files under `sources/` and are not method.
- [ ] ~~Learning → skill: a line in `CLAUDE.md` "What belongs in this file" that research lands in its skill in the same PR~~ deferred to the operator: it is the operator's call whether the rule is repo-wide (it is in memory today); every part above followed it.
