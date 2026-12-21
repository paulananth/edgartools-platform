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
- [x] `save --snapshot <folder>` writes the database dump, then AutoOntology's own Ossie export (semantic model, ontology, mapping) into the folder (operator, 2026-12-21: "start building the save command with ossie export") (2026-12-21 16:11 ET): `test_the_ossie_export_is_written_as_the_snapshot_and_replaces_the_one_before` and `test_an_export_member_that_is_not_a_document_of_the_folder_is_refused_and_nothing_is_written` failed first (`AttributeError: module 'semantic_views' has no attribute 'snapshot'`). Live: the dump was written, and the export stopped with AutoOntology's reason, exit 1
- [x] Review notes on `save` (2026-12-21 16:12 ET): Spec found the export sent the token through a plain request that follows redirects; it goes through the feed's site now, which follows none and sends its `Origin`. Standards and Spec found a refusal whose body is not JSON, an answer that is not a zip, and an export lacking a document each ended in a traceback or wrote too little; each stops now, before anything is written, and each document is written whole. `test_an_answer_that_is_not_the_whole_ossie_export_is_refused_and_nothing_is_written` failed first (`zipfile.BadZipFile`, then `DID NOT RAISE`) and `test_a_refused_export_names_autoontologys_reason_or_only_its_status` (`TypeError: exported() missing 1 required positional argument: 'token'`). GoF: leave it
- [ ] AutoOntology's model exports as Ossie: its converter refuses the live model because a relationship it inferred joins `silver.nport_holding.series_id`, a column in neither of that table's terms (Holding, Filing); `series_id` belongs to the Filing term, and AutoOntology offers no route to add it but a model import
- [ ] The snapshot committed to the repo, once it holds no value from the data (a sample or an example row)
- [ ] The ark's Ossie file is that snapshot: written by `save`, never edited by hand
- [ ] AutoOntology to OpenMetadata sync, one skill command that writes every kind: descriptions to table and column descriptions, terms to glossary terms, zones to domains, SQL attributes to Metric entities, custom analyses to Query entities, keys and joins to table constraints, the organization instruction to its place (confirmed on the live server first)
- [ ] `rules catalog publish` writes schemas, lineage, quality and run status to OpenMetadata, and no meaning there (operator, 2026-12-21: "rules catalog publish stops writing meaning but it should provide context and synonyms to auto ontology and validate")
- [ ] The rules give AutoOntology context and synonyms: each table's and column's definition and its synonyms, from the rules, written into AutoOntology
- [ ] The rules validate AutoOntology: a check that names each description, term or synonym in AutoOntology that differs from what the rules define, and fails on any
- [ ] The inventory's definitions seed AutoOntology once (the feed); after that AutoOntology holds them
- [ ] Skills say AutoOntology holds the context and OpenMetadata is synced from it: auto-ontology, auto-ontology-product-query, semantic-views, data-catalog, openmetadata, data-platform OWNERSHIP and GOVERNED, mdm-engineering REFINING-RULES
- [ ] Prove on the local servers: a change made in AutoOntology appears in OpenMetadata after one sync, and a second sync changes nothing
- [ ] Learning → skill
