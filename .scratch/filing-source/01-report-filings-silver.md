# Report filings (10-K, 10-Q, 8-K) as a silver source in the daily run

Status: in review

The annual, quarterly and current reports of every filer, with amendments and the SEC's variants, read from the
submissions folders already captured (the all-filers folder and each daily folder). No request to the SEC.

## Parts

- [x] Decide the target: silver, never a master; the company is found by a join on `master_binding` (2026-12-01 19:20 ET).
- [x] Profile the captured submissions: 76,230 filers, 8,065,661 recent filings, 941,229 of them in the three families, 18 forms, no duplicate key, every date one shape (2026-12-01 19:20 ET).
- [x] Reader `sources/sec.filing/filings.yaml`, silver table `report_filing`, `inputs.yaml` taking the all-filers folder and every daily folder (2026-12-01 19:20 ET).
- [x] Registered: source sequence, load jobs step `filing`, authorised sharing entry, provider entry and registry row (2026-12-01 19:20 ET).
- [x] Proved on real files: 3,000 filers read through the contract gave 151,833 rows, equal to an independent count; none with a bad key or an empty item value (2026-12-01 19:20 ET).
- [x] Tests: `tests/engine/test_report_filings_reading.py` (four cases), the source sequence and mastering tests, `rules check --source sec.filing` ok (2026-12-01 19:20 ET).
- [x] Mapping Document `sources/sec.filing/MAPPING.xlsx` written (2026-12-01 19:20 ET).
- [x] Hosted load: `aws-2026-12-01-filing-2` read the all-filers folder and the daily folder, 78,606 documents in 2 deliveries, none skipped; `silver.report_filing` holds 946,861 rows (941,229 from the all-filers folder plus 5,632 from the daily folder) (2026-12-02 10:00 ET)
- [x] Mirror: `silver.report_filing` added before the load; the readback showed 26 tables replicating, equal to the record (2026-12-02 10:00 ET)
- [ ] Catalog publish and readback of the new pipeline: blocked by ticket 30 (`rules catalog publish` stops on a provider-facts description readback of other sources)
- [ ] ~~Older filing pages~~ deferred: 2,887 filers list older filings in additional pages the capture does not hold; a source of them needs the operator's permission for the requests.
- [ ] ~~Items as a child table~~ deferred: 8-K items stay text as filed until a reader needs their members.
- [ ] ~~Document content (the text of a filing)~~ deferred: needs the operator's permission for each request.
- [x] Forms 3, 4 and 5 (with /A) join the table as report kind `ownership`, so each insider trade has its filing header: the local all-filers capture holds 3,225,379 such rows from 42,009 filers (the table holds 946,861 now); one test fails without the change on the form list and passes with it; `rules check --source sec.filing` ok; Mapping Document regenerated (2026-12-09 11:03 ET)
- [x] Hosted: deployed and loaded the all-filers folder again from the Mac (no AWS): 149 bundles, 76,230 documents, 30,662 new; the carry-on run took 83 min after the first stopped at its 120-min deadline; mirror refreshed (`mirror_refresh.py`: applied) (2026-12-09 18:26 ET)
- [ ] Read back from Gold that every insider accession has a filing row: 1,534 of 8,638 do (was 0 of 8,231). Of the 7,104 without one, measured in Gold:
  - 3,177 were filed in December 2026, after the all-filers capture (2026-09-30): a newer submissions capture adds them.
  - 3,720 are older than every insider form the issuer's captured file lists: they are in its additional pages, the deferred "Older filing pages" part, which needs the operator's permission for the requests.
  - 33 are of issuers whose file lists no insider form, 7 of issuers with no filing row: not yet explained.
- [ ] Other forms (13F, D, 13D/13G) are other parts of the same table or their own sources: not decided.
- [x] Learning → skill: `skills/data-onboarding/TARGETS.md`, a family of kinds is one pattern and a list a row owns stays text until read (2026-12-01 19:20 ET).

## Findings (explored, then checked on real files)

- 18 forms match: 10-K, 10-K/A, 10-K405, 10-K405/A, 10-KT, 10-KT/A, 10-Q, 10-Q/A, 10-QT, 10-QT/A, 8-K, 8-K/A, 8-K12B, 8-K12B/A, 8-K12G3, 8-K12G3/A, 8-K15D5, 8-K15D5/A. The 8-K family has 673,752 rows; 5 of them name no item.
- 10,982 target rows name no primary document; the column is nullable.
- 10-KSB and 10-QSB do not occur in the capture but the pattern admits them.
- The reader keeps the `recent` list only, as sec.ipo does.

## Questions and answers

- Which forms? The three families with amendments and variants, as asked ("10-K, 10-Q and 8-K ... must be part of sources and daily").
- Table type? Silver ("filings table is a silver or aux table gets id from mdm").

- [x] The first hosted load failed after 23 minutes: `silver.report_filing is append only: delivered rows change rows already landed under the same key`. Cause: each capture folder carries its own `observed_at`, so a filing in the all-filers folder and in a daily folder arrives with a different time. The table is `upsert` (2026-12-01 20:39 ET). Sibling tables that list a key in every capture (`sec.ipo`, `sec.registration`, `sec.prospectus`) need the same check before their next hosted load.
