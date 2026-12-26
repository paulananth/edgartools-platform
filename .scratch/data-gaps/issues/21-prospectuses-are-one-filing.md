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

<<<<<<< Updated upstream
- [x] Scope decided and requests permitted: 424B4, 424B1 and 424B5 filings of the last two years, about 15K, never 424B2. Asked with those forms and figures (estimated from 529 daily indexes on this Mac), the operator answered "yes, use many lanes as possible" (2026-12-25 20:36 ET)
=======
- [x] The requests are written from the bulk submissions file and fetched in one pass, not by the unit (about 11 s a filing on the hosted store, about 30 hours in all): 9,812 filings in nine quarters, counted by accession number (the 15K estimate counted a filing once for each company that lists it); 45 of 2024q4 fetched, 4 not held by the SEC (`test1.txt`) (`test_filings_are_fetched_once_into_the_capture_the_load_reads.py`) (2026-12-25 21:14 ET)
- [ ] A filing several companies list keeps the lowest CIK: counted and checked before the load
- [ ] The operator decides which 424B form types and how many years to capture, and permits the requests
>>>>>>> Stashed changes
- [ ] The count of filings, the requests and the bytes estimated from the daily index before the capture
- [ ] The captured folder added to `sources/sec.prospectus/inputs.yaml`, and loaded
- [ ] `prospectus_offering`, `prospectus_cover_line` and `prospectus_underwriter` counted again on the hosted store
- [ ] Learning → skill
