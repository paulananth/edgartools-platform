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
- [ ] The list of master record types answered: AutoOntology lists its view and reads no column of it, so two questions had no answer and one counted another table. Asked again once it is renamed to entity types; if still unanswered, the retrieval of small reference views is its own fault to find
- [ ] "How many different codes" of the exchange-name list was answered from the market identifier list. Cause not yet found: read what the two views' descriptions give the search, correct the one that does not say what it is, and ask again
- [ ] A count on `mdm.mastering_record` timed out: an engine table the context layer does not hold. The probe leaves engine tables out, and a test says so
- [ ] Values, duplicates and links are not tested by these questions: the declared joins' unfound rows counted (`semantic_views.py check`), and the load's own quality results read for the failing rules
- [ ] 2,505 of the 2,988 questions are not yet asked: asked in batches beside no load
- [x] Learning → skill: data-quality, a gap a run finds is planned without being asked (2026-12-23 08:01 ET)
