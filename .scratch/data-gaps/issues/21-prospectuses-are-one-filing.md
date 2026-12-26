# The store holds one prospectus offering

Type: task
Status: open
Kind: missing data
Blocked by: the operator's permission for each SEC request

Any question about prospectuses is meaningless until more are captured (operator, 2026-12-23). Data quality questions on the hosted
store found one row in `silver.prospectus_offering`, 6 in `prospectus_cover_line` and 22 in `prospectus_underwriter`, all of one filing.

1. **Why one offering?** The source loads one delivery, the folder `sec.prospectus/first-424b4`. 2. **Why one filing in it?** It was
captured as a first sample. 3. **Why nothing since?** No capture of the 424B form types from the SEC daily index has been asked for,
and no provider request is sent without permission.

## Checklist

- [x] Scope decided and requests permitted: 424B4, 424B1 and 424B5 filings of the last two years, about 15K, never 424B2. Asked with those forms and figures (estimated from 529 daily indexes on this Mac), the operator answered "yes, use many lanes as possible" (2026-12-25 20:36 ET)
- [x] The requests are written from the bulk submissions file, and filings are fetched in one pass, not by the unit (about 11 s a filing on the hosted store, about 30 hours in all): 9,812 requests in nine quarters, counted by accession number (the 15K estimate counted a filing once for each company that lists it) (`test_filings_are_fetched_once_into_the_capture_the_load_reads.py`) (2026-12-25 21:14 ET)
- [x] All nine quarters fetched, each with its receipts and the filings the SEC does not hold named: 9,812 filings asked, 7,636 held,
  2,172 named in `missing.jsonl` (404); 2024 Q4 has no such file, so its 4 filings not held are named nowhere (2026-12-26 08:36 ET)
- [x] A filing several companies list keeps the lowest CIK: the bulk file is read in CIK order and the first is kept
  (`test_a_filing_several_companies_list_is_asked_once_for_the_lowest_cik`); 9,812 requests are 9,812 filings (2026-12-26 08:36 ET)
- [ ] The count of filings, the requests and the bytes estimated from the daily index before the capture
- [ ] The captured folder added to `sources/sec.prospectus/inputs.yaml` (the nine quarters are added; 10 deliveries, in order), and loaded
- [ ] 2025 Q3: 1,465 of its 1,599 missing filings are one company's. Before the load is counted as complete, read whether the SEC
  holds them under another of the filing's companies; that is a SEC request, not yet asked
- [ ] `prospectus_offering`, `prospectus_cover_line` and `prospectus_underwriter` counted again on the hosted store
- [ ] Learning → skill
