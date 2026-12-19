# 03. The verifier's review findings

Status: resolved

The Tessl review of the store-scoped verifier (#2836) found one defect to fix, one advisory and one nit. Each is
real: the verifier counted every embedding of the database against the stores' objects, ignored every catalog relation
outside the stores, and compared counts where the lesson says names.

The gate's logic moved into a pure `judge` first, unchanged; the tests below failed on that unchanged logic with the
assertion named, and pass with the fix.

- [x] Each store table and column must be embedded, by its catalog id (an embedding's metadata `id` is the catalog object's: 11 of 11 tables and 124 of 124 columns of `rdm` matched): an extension's or a stale embedding cannot stand in for a store's. Test `test_a_store_column_without_an_embedding_fails_though_another_embedding_stands_beside_it`; its count-based form failed on the unchanged logic with `assert (True, 11) == (False, 6)` (2026-12-19 08:10 ET)
- [x] A catalog relation outside the stores passes only when it is an extension's own relation (a `pg_depend` row of type `e` from `pg_class` to `pg_extension`) the reader can read; any other fails the gate. Tests `test_a_catalog_relation_outside_the_stores_that_is_no_extensions_fails` and `..._the_database_no_longer_holds_fails`: the unchanged logic confirmed both and reported no such relation (`KeyError: 'not_an_extension'`) (2026-12-19 08:10 ET)
- [x] The stores' tables are compared by name and column count with the database, not by totals. Test `test_a_store_table_the_catalog_holds_in_place_of_anothers_fails_although_the_totals_agree` failed on the unchanged logic with `assert True is False` (2026-12-19 08:10 ET)
- [x] Live run on the hosted catalog, read-only: confirmed, 127 of 127 tables and 1,353 of 1,353 columns by name, 1,480 of 1,480 store objects embedded by id, 11 outside the stores, 0 not an extension (2026-12-19 08:10 ET)
- [x] The lessons hold the rule, not one run's figures (nit): the verifier lesson and the compilation lesson (2026-12-19 08:10 ET)
- [x] Review: Standards and Spec (risky-reviewer), GoF (reviewer): GoF leave it; fixed the extension test matching another catalog's object of the same oid (now `pg_class` to `pg_extension` only), embeddings checked by count where names were asked (now by id), and this ticket naming where the failing assertions came from (2026-12-19 08:10 ET)
- [x] Learning → skill: auto-ontology, Lessons, "Compare names to the expected set, never a count to a count": tables by name, embeddings by catalog id, outside relations only as an extension's own (2026-12-19 08:10 ET)
