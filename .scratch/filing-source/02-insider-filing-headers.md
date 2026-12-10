# Every insider filing has a filing row: read it from the filing's own SEC header

Status: in progress

Ticket 01's readback found 6,930 of 8,231 insider filings in Gold with no row in `silver.report_filing`. The filing
rows come from the companies' submissions files, and an issuer's file does not list the insider forms filed about it:
of the 1,382 insider filings that have a row, 1,372 came from another filer's file and 10 from the issuer's.

## Approvals

- 2026-12-09 19:54 ET, operator: "yes, capture both": a fresh daily submissions capture (Dec 1 to 8) and the issuers'
  older filing pages, from the SEC.
- 2026-12-09 20:03 ET, operator: "yes, build from the captured headers": drop the page capture and build the insider
  filing rows from the SEC header each captured insider filing already holds; no SEC request.

## Parts

- [ ] Daily submissions capture, Dec 1 to 8 (`sec_daily_capture.py --source sec.company --since 2026-12-01`), started 19:55 ET: it fetches each company and person every day's index names, so insider filings filed in December reach the table through their filers' files; then load the daily folders hosted
- [ ] ~~Older filing pages~~ deferred to no ticket: measured, none of the 3,753 older insider filings without a row falls in a page range its issuer's file lists (1,771 issuers list no pages; 1,982 filings fall outside every listed range); each is dated inside the issuer's recent list and absent from it. The pages would recover 0.
- [x] Reader: `sources/sec.filing/insider-filing-sgml.yaml`, target `insider` of sec.filing reading sec.ownership's captured folders (`inputs.yaml`: p07-cohort with its observed time, the daily and company folders), load job `insider-filing`; a target of sec.ownership was refused by the load (`lands silver table(s) report_filing with no silver-*.yaml spec in sources/sec.ownership`); `rules check --source sec.filing` ok (2026-12-09 20:18 ET)
- [x] Tests: `tests/engine/test_ownership_readings.py`, a captured-shape SGML filing gives one row with the issuer's CIK, form, kind `ownership`, amendment and dates (4 forms), a CIK without its zeros keeps ten digits, the reading shares the ownership reading's root and limits, its columns are report_filing's; 647 load, pipeline and writer tests pass (2026-12-09 20:18 ET)
- [x] Real files, engine: all 7,153 local insider files read, none refused, 6,523 filings, every one with an issuer CIK; they hold all 3,755 of the missing that are on this machine (2026-12-09 20:18 ET)
- [x] Disposable store `insider-headers`: `load --source sec.filing --target insider` of p07-cohort (30 s) and the company folder (5 s) landed 5,924 ownership rows for 1,878 issuers, dates typed, none without a period; all 3,755 missing filings have a row; the repeat load found 0 new documents (2026-12-09 20:18 ET)
- [ ] Register the changed spec (deployer login), load hosted, read back from Gold
- [ ] December's 3,175 insider filings: their captured documents are only in the hosted capture bucket, which this work may not use (operator: no AWS); they come through the daily submissions capture
- [ ] Stop the disposable store `insider-headers` after the hosted readback
- [x] Learning → skill: `skills/data-onboarding/TARGETS.md`, a table is landed by the source that holds its spec, and check that a file lists a row before choosing it to fill the row (2026-12-09 20:18 ET)

## Findings

- 8,231 insider filings in Gold; 1,301 have a filing row; 3,755 of the 6,930 without one are in the insider captures on
  this machine, 3,175 are not (December, captured to the hosted bucket).
- The SGML header writes ACCESSION NUMBER, CONFORMED SUBMISSION TYPE, CONFORMED PERIOD OF REPORT and FILED AS OF DATE
  once each; the acceptance time is a tag line the engine's header reader does not take, so it stays null.
- The processing identity holds every rules file of sec.filing, so this change makes the next load of the all-filers
  folder process its 76,230 files again (the same rows; the last hosted load of it took about 3 h 23 min). The hosted
  step loads only the insider folders and the new daily folders.
- The `filing` load job names its inputs (`all-76230`, `daily`): without them it would also take the insider folders,
  which only the `insider` target reads.
- Review (Haiku, three axes): the column test reads the engine's row; a test holds the insider inputs equal to
  sec.ownership's folders and exclusions. Kept: the shared root and limits (one extract per target, as the symbol
  reading), the null acceptance time (the header writes it as a tag line), no revision on the insider inputs (a revision
  is a floor over deliveries a source's store already holds; this target holds none).
