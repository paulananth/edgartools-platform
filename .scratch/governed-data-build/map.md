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

## Not yet specified

## Out of scope

- Data that never passes through Bezalel.
