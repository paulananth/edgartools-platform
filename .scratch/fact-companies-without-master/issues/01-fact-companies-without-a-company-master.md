# Companies with filed facts but no Company master

Status: resolved
Type: task

## Question

Why do 37 of the 395 companies in the hosted `silver.company_fact` have no Company master in MDM, and what makes them
resolve?

## What is known

- Measured on the hosted stores on 2026-12-10, after the Gold build (`snowflake_deploy.py gold`) at main #2545:
  - `company_fact`: 37 of 395 companies (239,299 rows) have a CIK that no Company master holds, and 1 of the 37 is set
    aside (`silver.set_aside`).
  - `company_split`: 5 of 96 companies (7 rows), each among the 37.
  - MDM holds none of the 37 CIKs under any kind (`mastering_identifier`, namespace `cik`): no master was made for them.
- Gold's link tests `company_fact_company_key_resolves` and `company_split_company_key_resolves` fail on this. The Gold
  views give these rows the unknown member, so a Gold reader sees no company for them.
- It is not a derived-build defect: `company_split` reads `company_fact`, and its 5 come from the 37.

## Parts

- [x] Find where each of the 37 stops: no captured submission, a submission whose source extract refuses it, a record
  withheld or deferred in mastering, or a key in another form. Count by cause, from the stores and the captures on the
  machine; no request to SEC without the operator's permission. Read on the hosted stores as the reader, 2026-12-10: 1 of
  the 37 is set aside; the other 36 have no record from any source in MDM and no identifier holding their CIK, and none of
  the 93,701 captured submissions files is theirs (they file 10-K and 10-Q; the daily capture takes the companies each
  captured day names, and these filed outside those days, and the full capture held only the companies then listed). One
  cause for all 36: no captured submission (2026-12-10 14:21 ET)
- [x] Capture the 36 submissions (operator, 2026-12-10: "Yes, capture the 36 (Recommended)"): the daily capture gains
  `--ciks <file>`, the capture file's documents for each named company into a `named-<yyyymmdd>` folder, no captured date,
  and `sources/sec.company/inputs.yaml` reads those folders (`named`). Test first: the named capture's folder, receipts and
  load reading failed (no `capture_named`); capture tests 69. Captured into `sec.submissions.company/named-20261210`: 36
  companies, 37 files (the ticker catalog too), none missing, 37 requests in 14 s (2026-12-10 14:21 ET)
- [x] The named deliveries load alone (operator, 2026-12-10: "Only the 36 now (Recommended)"): a full `company` load would
  process all 86,742 documents again and be refused at its first delivery's old revision (ticket 02), so `company-named`
  (`input: named`, the same facts and priority as `company`, waited for wherever `company` is) loads only them. Load-job
  tests 516 (2026-12-10 16:26 ET)
- [x] A lane takes a named subpipeline that shares its source and target with one the load does not name: the first
  `company-named` load (run local-20261210, 16:38 ET) waited 50 minutes with every lane idle, since `ready()` chose
  `company` (priority 1, not in the load), which held the pair (sec.company, mastering). `ready()` now chooses only among
  the load's subpipelines. Test first: the lane took nothing (`assert (None is not None)`); load-job tests 517 (2026-12-10 17:36 ET)
- [x] Load `company-named` on the hosted stores from the image, then read back: each of the 36 CIKs held by a Company:
  run local-20261210-named, 37 documents in 256 s; read as the reader, 36 of 36 CIKs mastered and 0 companies with facts
  lack a master (2026-12-10 18:44 ET)
- [x] Fix the cause by configuration or the existing load (a capture, a reload, a rule), with the operator's word for
  any provider request or hosted write: the named capture and the `company-named` load above, both on the operator's word
  (2026-12-10 18:44 ET)
- [x] Gold's two link tests pass on the hosted store after the fix: the Gold rebuild exited 0 with every test passing;
  `check_gold.py` reads all 6,025,281 company-fact keys in scope resolved (10 held back by Set Aside) and all 147
  company-split keys (2026-12-10 18:44 ET)
- [x] Learning → skill: data-operations `PROVIDERS.md` (sec.company) says a company no captured day named is captured
  by `--ciks` into `named-<yyyymmdd>` and loaded by its own subpipeline (2026-12-10 18:44 ET)
