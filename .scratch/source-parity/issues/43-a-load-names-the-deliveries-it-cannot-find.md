# A load names the deliveries it cannot find

Type: task
Status: open

Silver lists 318,788 filings of 13F holdings reports (13F-HR and amendments) and holds holdings for 52 (hosted store, read as the catalog reader, 2026-12-20).
The loads of 2026-12-17 and 2026-12-18 were given 52 documents and loaded 52: the loader is not at fault.

1. The history was never captured: a 52-file cohort and five daily folders (99 filings) are all there is.
2. Those loads ran on this machine, whose captures folder lacks folders the bucket holds: 13F holdings 5, ownership 5, Form ADV 5 months, submissions 1, GLEIF 2.
3. A folder pattern that finds nothing is named only when the whole subpipeline has no delivery; beside a cohort folder it is skipped without a word.

- [x] Root cause, from the load logs, Bookkeeping, the stores and both capture places (2026-12-20 14:17 ET)
- [x] Learning in the skills (2026-12-20 14:17 ET): data-operations (the two capture places, what a green load proves), production-support (never offered or not loaded)
- [ ] The load and its prerequisite check name a pattern that finds no folder, and stop unless the input may be empty (asked of the operator 2026-12-20)
- [ ] Every load reads one captures place (asked)
- [ ] The missing folders are loaded into the hosted store (asked)
- [ ] The 13F history: the operator's word on the provider requests, and the quarterly data sets or filing by filing
- [ ] 3,586 companies with company facts have no Company master: 3,587 of the 3,658 unfound filers are in no captured submissions folder here
- [ ] Tessl on the skills PR (two Minor): production-support says matching document counts rule out load-side causes, which they do not alone; HOSTED-MIRRORING lists Snowflake settings in the record's composition; fix both lines or answer each thread
- [ ] Learning → skill
