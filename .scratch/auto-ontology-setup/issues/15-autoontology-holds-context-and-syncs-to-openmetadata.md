# AutoOntology holds the context, and all of it syncs to OpenMetadata

Status: open

AutoOntology is the one system that holds context: descriptions, glossary terms, domains, metrics, worked queries, keys and
joins, the rules every answer keeps, and what it learns. Everything it holds syncs one way to OpenMetadata (operator,
2026-12-21: "yes, but all must sync back to openmetadata", answering whether AutoOntology should be the single context system
with OpenMetadata out of the answer path). OpenMetadata is the catalog people read; nothing in answering reads it, and nothing
edited there comes back.

Why not OpenMetadata in the middle (the analysis the operator accepted, 2026-12-21: "looks to me openmetadata will be a overkill
and impediment"): AutoOntology answers only from its own database and has no OpenMetadata connector, so a record in OpenMetadata
needs a sync into AutoOntology as well as the record; the answers improved from context written into AutoOntology, with no part
from OpenMetadata; an edit in OpenMetadata passes no review or test, and a UI edit cannot be told from an API one.

Research: `.scratch/auto-ontology-setup/research/openmetadata-meaning-two-way.md` (OpenMetadata 2.0.7 read and write API),
`.scratch/auto-ontology-setup/research/apache-ossie-semantic-model.md` (Ossie).

## Parts

- [x] Research OpenMetadata's read and write API at the pinned 2.0.7 (2026-12-21 14:45 ET): the research note, each claim cited to its source; the live server was stopped, so its version is read from the pinned compose file
- [ ] ~~OpenMetadata owns business meaning, fed to AutoOntology, suggestions back~~ replaced by the operator's ruling above: AutoOntology holds the context
- [ ] `save` keeps AutoOntology recoverable: the database dump and its own Ossie export, the export committed to the repo as a snapshot whose diff shows each change (the open part of ticket 14 moves here)
- [ ] The ark's Ossie file is that snapshot: written by `save`, never edited by hand
- [ ] AutoOntology to OpenMetadata sync, one skill command that writes every kind: descriptions to table and column descriptions, terms to glossary terms, zones to domains, SQL attributes to Metric entities, custom analyses to Query entities, keys and joins to table constraints, the organization instruction to its place (confirmed on the live server first)
- [ ] `rules catalog publish` writes schemas, lineage, quality and run status to OpenMetadata, and no meaning there (operator, 2026-12-21: "rules catalog publish stops writing meaning but it should provide context and synonyms to auto ontology and validate")
- [ ] The rules give AutoOntology context and synonyms: each table's and column's definition and its synonyms, from the rules, written into AutoOntology
- [ ] The rules validate AutoOntology: a check that names each description, term or synonym in AutoOntology that differs from what the rules define, and fails on any
- [ ] The inventory's definitions seed AutoOntology once (the feed); after that AutoOntology holds them
- [ ] Skills say AutoOntology holds the context and OpenMetadata is synced from it: auto-ontology, auto-ontology-product-query, semantic-views, data-catalog, openmetadata, data-platform OWNERSHIP and GOVERNED, mdm-engineering REFINING-RULES
- [ ] Prove on the local servers: a change made in AutoOntology appears in OpenMetadata after one sync, and a second sync changes nothing
- [ ] Learning → skill
