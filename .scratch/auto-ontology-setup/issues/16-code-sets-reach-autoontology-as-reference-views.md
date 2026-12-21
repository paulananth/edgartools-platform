# AutoOntology reads the code sets as reference views, never raw RDM

Status: open

Operator, 2026-12-21: "may be raw rdm code cannot be exposed to ontology create the views and expose the actual code sets
to ontology as refrence data make this part of a skill". This narrows the ruling of 2026-12-18 ("all 126, no exceptions")
for RDM: AutoOntology reads one view per published code set, and none of RDM's own tables.

Why: AutoOntology read `rdm.code` with its versions, drafts and its foreign key from a code to its parent code, which its
Ossie converter follows without end (ticket 15). A reader names the code set it means, as Gold does: the platform already
renders one view per published code set (`ref_<code set>`, data-modeling GOLD), and the store gets the same list.

## Parts

- [x] One list of code sets, rendered for Gold and for the store: the store's views are the Gold rule's names and columns over `rdm.published_code`, one code set's one published version each, compiled for each supported database (tests/storage_adapters/test_rdm_reference_views.py on PostgreSQL and MySQL; failed first with ImportError, no `bezalel.rdm.reference`) (2026-12-21 17:02 ET)
- [x] `rdm init` (the owner) makes the `reference` schema and its views, again after each publish: a view of a code set no longer published goes, a new one comes (the same tests: a code set no longer published loses its view, a second run changes nothing, an empty list is refused) (2026-12-21 17:02 ET)
- [x] AutoOntology's source names `mdm`, `reference` and `silver`; reader provisioning revokes what it granted on a schema the source no longer names (tests/integration/test_autoontology_reader.py: a store the source no longer names is unreadable after the next provisioning; failed first with "Catalog reader can read relations other than its stores'") (2026-12-21 17:02 ET)
- [x] The worked queries, declared questions and rules text read the reference views, not `rdm` (no `rdm.` left in the ark's semantic views; tests/contracts/test_semantic_views.py passes) (2026-12-21 17:02 ET)
- [x] Review of the PR: a view that stays is replaced in place, so a reader's grant survives the next run (tests/storage_adapters/test_rdm_reference_views.py::test_a_reader_granted_a_view_still_reads_it_after_the_next_run_moves_it_to_another_version; failed first on PostgreSQL with "permission denied for view ref_iso_4217_currencies") (2026-12-21 17:07 ET)
- [x] The hosted store's `rdm` belongs to the deployment group, which may make no schema, so no one login ran `rdm init` with the views: `bezalel rdm reference` makes them on its own, guarded for the `reference` schema, making the schema only when missing; a view filters by code set alone and follows each publish (tests/storage_adapters/test_rdm_reference_views.py: a group member refreshes the views, failed first with InsufficientPrivilege; the owner is refused on a group's schema, failed first with DID NOT RAISE; a view follows a publish, failed first with no rows) (2026-12-21 17:30 ET)
- [x] The hosted reset runs `rdm reference` after `rdm init` (infra/scripts/reinitialize-hosted-stores.sh; review of #2925; shell lint) (2026-12-21 17:32 ET)
- [ ] ~~MySQL RDM holds no `rdm.published_code`, so `rdm reference` has nothing to read there~~ deferred: the published codes are written on PostgreSQL alone today, before and apart from this ticket; a MySQL RDM store needs them first
- [x] `apply` removes our worked queries no longer declared: four from before the reference views still joined `rdm.published_code` (tests/contracts/test_semantic_views.py::test_a_worked_query_of_ours_no_longer_declared_is_removed_and_anothers_is_left_alone; failed first with AttributeError, no `undeclared`) (2026-12-21 18:02 ET)
- [x] The verifier counts and removes the SQL attributes AutoOntology's compilation wrote over `rdm` (11 live, none by a person or certified), and the terms only they used (tests/integration/test_autoontology_reader.py::test_a_generated_sql_attribute_that_reads_outside_the_stores_is_left_over_and_its_term_goes_with_it; failed first with TypeError, no `stores` argument; after review it names the database's own schemas outside the stores, so `EXTRACT(... FROM v.day)` and an alias are not reads, and a comma join and a quoted name are) (2026-12-21 18:15 ET)
- [ ] Each reference view carries its code set's name and definition into AutoOntology
- [x] `unlink` and its skill paragraph are removed once no RDM table reaches AutoOntology (command, test and skill paragraph removed; tests/architecture passes) (2026-12-21 17:02 ET)
- [x] Skills: data-modeling GOLD's rule covers both renderings; auto-ontology names the scope and the ruling; semantic-views says a code column joins its reference view (data-modeling GOLD, data-platform STORES, auto-ontology, semantic-views) (2026-12-21 17:02 ET)
- [ ] Live: `rdm reference` as the owner on the hosted store, provisioning hands `reference` to the deployment group, sync, left-over terms removed, feed, apply, then `save --snapshot` passes with no `unlink`, and a question of each domain that reads a code set matches the store
- [ ] Learning → skill
