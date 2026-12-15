# The governed-data design, built

Status: open
Labels: wayfinder:map

## Destination

Any dataset that enters through Bezalel becomes a Governed Dataset in OpenMetadata and, once Certified, gives insight in AutoOntology, built as the `governed-data` map designed it: the inventory derived from the rules and versioned by the rules digest, one adapter contract for every catalog and semantic layer, quality rules on every source with results visible after every load, and a steward's Certified entry as the gate.

## Notes

- Start with the data quality checks register in OpenMetadata (operator, 2026-12-14: "Start from creating dq checks register in Open Metadata then close the map by creating tickets").
- The design and its decisions: `.scratch/governed-data/map.md` and its seven resolved tickets. The research: `docs/research/catalog-ontology-decoupling-2026-12-13.md` and `docs/research/datakitchen-testgen-generation-2026-12-14.md`.
- Reference releases: OpenMetadata 2.0.7 and AutoOntology v1.4.0.
- Skills: data-quality (and its GENERATE.md), data-onboarding, data-profiling, data-catalog (PORTABILITY.md), openmetadata, auto-ontology, data-platform (GOVERNED.md), data-operations.
- Standing rules that bind every ticket: configuration only for a source; build generic; the platform is database neutral; the catalog is published one way from the rules; AutoOntology never writes to OpenMetadata; prove each change on a real case on a disposable store; say what is.

## Decisions so far

- A table exposed to AutoOntology must state a DQ Check (operator, 2026-12-14): the exposure manifest counts each table's checks and AutoOntology's connection refuses a table with none. Measured on the real exposure list: its 8 tables (5 core silver, 2 MDM final, `published_code`) state none, so AutoOntology reads nothing until they do.
- A mastered kind's identifier limits are not DQ Checks (operator, 2026-12-14: "A", over a way for the merge to report a result for them): the merge enforces them and sends a master that breaks one to review, no load reports a result for them, so the catalog holds no case for them. The inventory states each limit under its kind.
## Not yet specified

- The six core silver tables the exposure ceiling lets leave the stores (`master_binding`, `relationship`, `relationship_evidence`, `relationship_path`, `set_aside` and `changed_partition`) are in no catalog entry and carry no DQ rule (measured 2026-12-14 on the rules and a real store). They are in scope: whether each is a Governed Dataset of its own or part of the mastered kinds is open.
- DQ coverage of the silver tables: 70 of the 91 silver tables of the sources have no rule (`iapd.adv.fund` 19 of 19, `sec.ncen.registrant` 23 of 24, `sec.ncen.fund` 16 of 26, and others). Which are worth a rule is the data-quality worth gate's call, table by table, from each profile.

## Out of scope

- Data that never passes through Bezalel.
- The operational stores (Bookkeeping, the Change Journal's working tables, the rules database and the silver control tables `table_spec` and `build_checkpoint`), the MDM working tables (`mastering_*` other than the final two the exposure ceiling names) and the intermediate RDM tables (every RDM table but `published_code`) (operator, 2026-12-14: "Operational stores and MDM working tables and any RDM intermediate tables should be out of scope"). They are not Governed Datasets, so no catalog entry or DQ rule is owed for them.
