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

- A table exposed to AutoOntology must state a DQ Check (operator, 2026-12-14; "Hold the tested ones, list the rest"): the exposure manifest counts each table's checks, AutoOntology's connection holds the tested tables and its configure report lists the rest. Measured on the assembled exposure list: 99 tables, 22 silver tables tested, 74 silver, 2 MDM and `published_code` not. AutoOntology should hold all Gold (operator): Gold is 116 views (96 facts, 21 with a test; 20 dimensions, calendar, base, detail and code-set views with none); the manifest still names mirror tables, not Gold views, so reading Gold is a separate step.
- A mastered kind's identifier limits are not DQ Checks (operator, 2026-12-14: "A", over a way for the merge to report a result for them): the merge enforces them and sends a master that breaks one to review, no load reports a result for them, so the catalog holds no case for them. The inventory states each limit under its kind.
- [The Certified entry, its checks and its report](issues/05-certified-entry-and-checks.md): a Certified dataset's rule with no result fails the check and the load stays green; adding it to AutoOntology's reads is deferred to ticket 07
- [The inventory every destination reads](issues/06-the-inventory.md): the inventory holds the mastered kinds, sources and silver tables, and the catalog plan reads owners and Certified tables from it
- [The profiler reads any supported database](issues/13-profiler-reads-any-database.md): proved on PostgreSQL and MySQL with the same invented tables

## Not yet specified

- The six core silver tables (`silver/` beside the sources) are a dataset named `core`, owned by `silver/owner.yaml`, with a catalog entry each; none has a DQ rule yet, since a rule needs a loaded master set to count on.
- DQ coverage of the silver tables of the sources: the N-CEN family was profiled (655 proposals, 312 dropped as trivial by the worth gate, the rest written or measured to fail no row), so its unchecked tables are judged not worth a rule, not forgotten. `iapd.adv.fund` (19 tables) and `sec.company-facts` (3) are not yet profiled for rules.
- A rule on the mastered kinds' own field values (a `company` or `security` record after the merge): no check kind reads a mastered record's output today, so this is a new capability to design, not a rule to write.

## Out of scope

- Data that never passes through Bezalel.
- The operational stores (Bookkeeping, the Change Journal's working tables, the rules database and the silver control tables `table_spec` and `build_checkpoint`), the MDM working tables (`mastering_*` other than the final two the exposure ceiling names) and the intermediate RDM tables (every RDM table but `published_code`) (operator, 2026-12-14: "Operational stores and MDM working tables and any RDM intermediate tables should be out of scope"). They are not Governed Datasets, so no catalog entry or DQ rule is owed for them.
- Vocabulary tables: the RDM code sets (`securityType`, `exchCode`, `marketSector` and the other profile-derived code sets), the pinned relationship types of `mdm.relationships`, and the silver tables the `openfigi` profile only proposes (no silver spec registers them). They hold reference vocabulary or no data, so no DQ Check is owed (operator, 2026-12-14: "Agreed" to ruling them out).
