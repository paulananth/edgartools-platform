# Reduce repeated JSON reads in the set-aside build

Status: open

Problem: The Dec 5 finish on loader f4eae804 took 728.8 seconds. Set-aside took 368.2 seconds and the assertion read took 171.8 seconds. The run published 715,177 set-aside rows, 431,965 links and 4,668,013 bindings after the company prelude loaded zero documents.

Root cause proved locally: For every identifier path, PostgreSQL searched the entire deferred filing JSON again. The hosted total includes both that read and the snapshot write, so the benchmark does not attribute all 368.2 seconds to parsing.

Fix: Extract the raw record and Probable Kind together, then apply the existing identifier path projection to that smaller record. Measure contract lookup, read and formatting, and snapshot write separately.

- [x] Record elapsed time and counts from the instrumented hosted run (2026-12-05 19:42 ET).
- [x] Isolate repeated JSON extraction on PostgreSQL 16 using 80,000 invented filings. Alternating runs took 3.05–3.25 s before and 1.40–1.47 s after; every projected row matched (2026-12-05 19:42 ET).
- [x] Keep existing identifier, declined-value, deletion and tie-breaking behavior. The phase test failed without the new markers; three PostgreSQL and three MySQL adapter tests and seven links tests passed with the change (2026-12-05 19:42 ET).
- [x] Add a partial source-code index for classification rows. PostgreSQL 16 on 300,000 invented deferred rows moved from 6,123 buffers and 20.0 ms to 105 buffers and 12.3 ms for source discovery. The application query plan test failed without the index and passed with it (2026-12-05 19:43 ET).
- [ ] Verify set-aside subphase timings and equivalent output on a comparable hosted run. The finish target remains 180 seconds.
- [ ] Remove the company prelude from finish-only AWS runs. An empty list currently fails the activity worker's begin validation; the prelude is outside the measured links elapsed time.
- [x] Learning → skill: HOSTED-LOADS.md describes the set-aside subphases and the classification-source index check (2026-12-05 19:42 ET).
