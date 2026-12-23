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
  - [ ] The hosted RDM's blank rows filled from the same words, counted before and after
  - [ ] `feed --schema reference` run, and the two questions asked again
  - [ ] The RDM read of the feed tested on more than one store
- [ ] A count on `mdm.mastering_record` timed out: an engine table the context layer does not hold. The probe leaves engine tables out, and a test says so
- [ ] Values, duplicates and links are not tested by these questions: the declared joins' unfound rows counted (`semantic_views.py check`), and the load's own quality results read for the failing rules
- [ ] 2,505 of the 2,988 questions are not yet asked: asked in batches beside no load
- [x] Learning → skill: data-quality, a gap a run finds is planned without being asked (2026-12-23 08:01 ET)
