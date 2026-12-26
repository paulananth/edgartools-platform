# A company says why it reports no parent

Type: task
Status: open
Kind: loader issue

GLEIF publishes a file of parent exceptions: for each LEI and each parent asked about (direct or ultimate), why none is reported
(natural persons, no known person, not public, and so on). The publication of 2026-12-20 holds 6,562,010 of them. The daily capture
fetches the file and the rules read it (`gleif.reporting_exceptions.v1`), but no job loads it, so a company without a parent link
cannot be told from one that did not report. The merge would set every record aside with its whole body, so it is not the way in.

**Operator, 2026-12-22:** "Agreed", to building this table without holding up the coming load; "Create a ticket and ISIN-to-LEI stays
out for now".

**Out of scope:** GLEIF's ISIN-to-LEI file. No loader reads it: it named an issuer for 169 of 8,062 ISINs (rebuild-priorities
ticket 248). To take it up again, first match it against the Securities held then.

## Checklist

- [x] The file profiled: 6,562,010 records, one per LEI and parent asked about; 182 repeat a reason; ten reason codes, all in the
  checks (data-profiling run, 2026-12-21 publication) (2026-12-26 11:26 ET)
- [x] Silver tables `gleif_parent_exception` and `gleif_parent_exception_reference`, keyed by place in the record; checks measured
  with the writer's own code (99 rows with a wrong LEI check digit); match shares measured: 0.83 and 0.73, the rest held back
  by the Company rule (contract and architecture suites) (2026-12-26 11:26 ET)
- [ ] ~~The Company's master id as a column~~ deferred: silver holds no master id; the `lei` link finds the Company
- [ ] The reason code list in RDM, after the load: GLEIF's format page gives no definition for five codes, and RDM codes need one
- [x] A load job for the newest file alone, straight to silver (`gleif-parent-exceptions`; `load --prerequisites` reads one
  document) (2026-12-26 11:26 ET)
- [x] A record GLEIF marks deleted refuses the file, so does a record with no reason
  (`test_a_record_marked_deleted_refuses_the_file`, `test_a_record_with_no_reason_refuses_the_file`) (2026-12-26 11:26 ET)
- [x] The merge reading `gleif.reporting_exceptions.v1` and the engine options only it used removed (suite, repository search) (2026-12-26 11:26 ET)
- [ ] ~~Proved on a disposable store, the whole file timed before the hosted load~~ deferred to ticket 43: no proof once tests and
  review pass (operator, 2026-12-22); the time is read from the first pieces of the hosted load
- [ ] Loaded to the hosted store and counted against the file's own record count (load list, ticket 43)
- [ ] Asked of AutoOntology: which companies report no parent, and why (after the load)
- [x] Learning → skill: a list in a record is keyed by its place, a file read in pieces is not a snapshot (PR #3066, merged) (2026-12-26 11:40 ET)
