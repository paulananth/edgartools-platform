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

- [ ] The file profiled: its key (LEI and category, or more when a record states several reasons), its reasons and its dates
- [ ] A silver table: LEI, category, reason, the Company's master id; its spec, checks and the reason's code list in RDM
- [ ] A load job for the newest file alone, straight to silver, never through the merge
- [ ] Proved on a disposable store with real records; the time for the whole file measured before the hosted load
- [ ] Loaded to the hosted store and counted against the file's own record count
- [ ] Asked of AutoOntology: which companies report no parent, and why
- [ ] Learning → skill
