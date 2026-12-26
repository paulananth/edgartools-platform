# The query writer sees only five values of a code column

Status: open

AutoOntology keeps every value of a text column with 25 or fewer, but shows the model that writes a query only the first
five, and cuts a column description at 160 characters. Operator, 2026-12-24: add the code meanings to the column
descriptions, expose every value, and make it a rule.

- [x] Columns found from the store's statistics, since AutoOntology's samples miss some (2026-12-24 18:42 ET)
- [x] Meanings in six column definitions, each within 160 characters; long lists, and columns with no spec, in the model's instructions (2026-12-24 18:42 ET; contracts tests 284 passed)
- [x] The feed report names a column whose definition lacks a sampled value (`values_not_in_definition`) (2026-12-24 18:42 ET; its test failed first with `KeyError`)
- [x] Rule in the auto-ontology skill (2026-12-24 18:42 ET)
- [x] The `custody_type` definition gives the words the column holds, in place of the numbers 1 to 9 (2026-12-24 18:42 ET)
- [x] Three reviews (reviewer, Haiku: Standards, Spec, GoF); wrong meanings, the full `basis` notes and whole-word matching fixed (2026-12-24 18:46 ET; 291 tests passed, the new one failed first)
- [x] Pull request and merge of the code meanings (2026-12-24 19:19 ET; #3018)
- [ ] After the revenue rebuild: register the changed specs (a definition only, no reload), feed, apply the views
- [x] `basis` spells the note one way, "excludes amortization": `test_one_note_is_spelled_one_way_in_every_taxonomy` failed first (2026-12-25 22:03 ET)
- [ ] Line items derived again on the hosted store, with ticket 11's
- [x] `published` typed as a time with a zone in the 20 Form ADV specs that held it as text (contract and architecture suites) (2026-12-26 11:49 ET)
- [x] The drop, register and forced reload of the 20 tables are the first step of the ordered load list (ticket 43, row 0), so the change merges without a load (2026-12-26 14:06 ET)
- [ ] The reload, on the operator's word to load
- [x] Saved queries: the rules reach the query writer whole, in the organization instruction; the query's SQL is cut at 500 characters (2026-12-24 19:19 ET; live instruction compared with the files)
- [x] The five longer queries are within 500 characters and a longer one is refused (2026-12-24 19:22 ET; `test_a_model_that_cannot_be_read_whole_is_refused_by_name` failed first: did not raise; reviewed, reviewer: Standards, Spec, GoF)
- [x] Learning → skill: auto-ontology, "Every value of a code column is shown" (2026-12-24 18:42 ET)
