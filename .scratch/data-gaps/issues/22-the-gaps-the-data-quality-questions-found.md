# The gaps the data quality questions found

Type: task
Status: open
Kind: missing data and query layer
Blocked by: none

300 data quality questions on the hosted store, 2026-12-23. The missing prospectuses are
[ticket 21](21-prospectuses-are-one-filing.md).

## Checklist

- [x] Seven tables with no row count counted on the hosted store: none is empty (`mastering_master` 3,623,945 rows, `master_binding` 5,018,449, `set_aside` 735,249, `table_context` 99, `table_spec` 99, `thirteenf_filing` 416,937, `thirteenf_holding` 11,940,027) (2026-12-23 08:01 ET)
- [x] AutoOntology's 14 terms left by dropped tables removed (`catalog-auto-verify.py --remove-left-over`, reads back 0) (2026-12-23 08:01 ET)
- [ ] **A code list says nothing about itself.** Root causes: the feed described only silver tables, and the rebuild script a hosted reset ran wrote a blank name, definition and source into `rdm.code_set` and dropped usage and hints. RDM is the record; one rebuild path; the feed reads RDM
  - [x] One rebuild path, `reload_rdm.py`, records everything and reports a clear run's progress; `test_a_code_list_says_what_it_is.py` failed first (no `progress`, no `reference_datasets`) (2026-12-23 08:43 ET)
  - [x] The hosted RDM's blank rows filled from the same words: rebuilt from git, code lists with a blank definition or source read back 0 of 14, usage rows 0 to 13, hints 0 to 22 (2026-12-23 10:34 ET)
  - [ ] `feed --schema reference` run (266 tables and columns, 0 failed) and the two missed probe questions asked again
  - [ ] The RDM read of the feed tested on more than one store
- [ ] A count on `mdm.mastering_record` timed out: an engine table the context layer does not hold. The probe leaves engine tables out, and a test says so. The same run got a wrong different-values count of `records` on `mdm.mastering_delivery`, an engine table too (expected 969)
- [ ] Values, duplicates and links are not tested by these questions: the declared joins' unfound rows counted (`semantic_views.py check`), and the load's own quality results read for the failing rules
- [ ] 2,505 of the 2,988 questions are not yet asked: asked in batches beside no load
- [x] 200 new questions on Luna, 100 data model joins and 100 data quality: all right (2026-12-23 11:36 ET)
- [ ] "How many entity types are there?": the query returns 7 rows and the sentence says 5 (three times, the last after a full re-sync). Probable cause, not confirmed: 5 of the 7 have golden records. Plan: read the answer's trace, then fix the term's definition or add an instruction
- [x] AutoOntology was out of step after the RDM rebuild: the old list's entries stayed until `sync-auto` removed 27; verify, both feeds (`not_imported` 0) and semantic views then passed (2026-12-23 11:56 ET)
- [ ] The AutoOntology verify passes when one table is swapped for another with the same column count, before a re-import. Plan: compare the imported table names with the store's in `catalog-auto-verify.py`, with a test
- [ ] "In how many rows is `label` empty" on the exchange list: the query counted every row and never tested for empty. Plan: an instruction in the semantic views that an empty-value question filters for null or empty text, then ask again
- [ ] Gold build on the hosted store (2026-12-23): 188 pass, 11 link tests fail (rows whose company, CIK or CUSIP finds no golden record), `fact_thirteenf_holding` skipped. Plan: count the unresolved keys per test, read the held-back reason for each, then fix the mastering or declare the share
- [x] Learning → skill: data-quality, a gap a run finds is planned without being asked (2026-12-23 08:01 ET)
