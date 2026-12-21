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
- [x] `series_id` of `silver.nport_holding` is in the Filing term (operator, 2026-12-21: "yes add series_id to the filing term, find conflicting terms in the ontology context") (2026-12-21 16:27 ET): `semantic_views.py place --table silver.nport_holding --column series_id --term Filing` backed up AutoOntology's database, imported the attribute without replacing anything, with the rules' definition, and read back one attribute gained and none lost. `test_a_column_is_placed_in_the_term_it_belongs_to_with_its_rules_definition` and `test_a_column_that_cannot_be_placed_is_refused_by_name` failed first (`AttributeError: module 'semantic_views' has no attribute 'placed'`)
- [x] Conflicting terms found in AutoOntology's context (2026-12-21 16:27 ET): four tables carry more than one term, no column sits in two terms, no two terms share a name, and every column a relationship joins on is in exactly one term of its table (the one that was not, `series_id`, is placed above). The export then stops on one conflict more: `rdm.code`'s own foreign key from a code to its parent code shares the key columns code set and version, and AutoOntology's ontology converter takes any link holding a key column as the code's identity, so it follows the code to itself without end (HTTP 500, `RecursionError`). A copy of the model without that one foreign key converts whole
- [x] AutoOntology's model exports as Ossie (operator, 2026-12-21: "remove the rdm.code self foreign key from auto ontology") (2026-12-21 16:32 ET): `semantic_views.py unlink --table rdm.code` backed up and removed the 3 foreign-key column pairs of `rdm.code` to itself from AutoOntology's catalog; the store keeps the key, and each import brings it back. `save --snapshot` then wrote all three documents. `test_unlinking_a_table_removes_its_foreign_keys_to_itself_and_no_other` failed first (`AttributeError: module 'semantic_views' has no attribute 'unlink'`)
- [x] Review notes on `place` (2026-12-21 16:32 ET): Spec found the import's conflict check could never fire with nothing replaced (a conflict answers 409); the 409 now names the kinds it already holds, and a refusal says the attribute may be in. The proof of a placement is `placed_only`, the one attribute gained and none lost, `test_a_placement_is_proved_only_by_that_one_attribute_gained_and_none_lost` failing first (`AttributeError: module 'semantic_views' has no attribute 'placed_only'`). A `--table` without its schema is refused. GoF: leave it
- [ ] The snapshot committed to the repo once it holds no value from the data: the export carries 1,353 `sample_values` lists and 123 embedded native blocks in `semantic_model.yaml`, and 10 sample keys in `ontology.yaml`; `save` strips them before it writes
- [ ] The ark's Ossie file is that snapshot: written by `save`, never edited by hand
- [ ] AutoOntology to OpenMetadata sync, one skill command that writes every kind: descriptions to table and column descriptions, terms to glossary terms, zones to domains, SQL attributes to Metric entities, custom analyses to Query entities, keys and joins to table constraints, the organization instruction to its place (confirmed on the live server first)
- [ ] `rules catalog publish` writes schemas, lineage, quality and run status to OpenMetadata, and no meaning there (operator, 2026-12-21: "rules catalog publish stops writing meaning but it should provide context and synonyms to auto ontology and validate")
- [ ] The rules give AutoOntology context and synonyms: each table's and column's definition and its synonyms, from the rules, written into AutoOntology
- [ ] The rules validate AutoOntology: a check that names each description, term or synonym in AutoOntology that differs from what the rules define, and fails on any
- [ ] The inventory's definitions seed AutoOntology once (the feed); after that AutoOntology holds them
- [ ] Skills say AutoOntology holds the context and OpenMetadata is synced from it: auto-ontology, auto-ontology-product-query, semantic-views, data-catalog, openmetadata, data-platform OWNERSHIP and GOVERNED, mdm-engineering REFINING-RULES
- [ ] Prove on the local servers: a change made in AutoOntology appears in OpenMetadata after one sync, and a second sync changes nothing
- [ ] Learning → skill
