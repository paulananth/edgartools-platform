# A load takes named files from the captured folders

Status: open
Type: feature

Operator, 2026-12-08: "all you need is a way to find the files", no separate job and no copied folder; then "Yes, test it
by loading missing N da file into S3 from local mac". A request names files with its steps; each is loaded from the
newest folder whose receipts list it.

## Parts

- [x] `load --document`, the load jobs' `--documents`, the task's `files` and both state machines; no list loads as before (12 new test cases and the changed force-carrier test failed first) (2026-12-08 09:03 ET)
- [x] The newest day folder holding the company's file uploaded to S3 as it is: the folder was absent there, then 73 objects, 142 MB, 14 s, receipts last (2026-12-08 09:03 ET)
- [x] Real check: the job finds the file in the S3 folders (listing 42 folders 17.2 s, finding 0.1 s); a local load of only that file took 8 s and one rebuild 11 s, 437 line items and 760 measures (2026-12-08 09:03 ET)
- [x] Three reviews, `risky-reviewer` (Sonnet): the `lanes` task skipped the files check, a listed file the target does not read loaded nothing, a plan of an unknown name failed; each fixed with a test that failed first; files now go with exactly one step; GoF nothing. Older copies loaded later cannot remove newer facts (`company_fact` is an upsert by filing). 727 tests pass (2026-12-08 09:03 ET)
- [ ] Deployed and run on AWS for that one file, each step timed
- [ ] Read back from Gold
- [ ] Feed the names from `silver.report_filing` (step 2)
- [ ] A run of named files is recorded as the step's `done` line: `--catalog-status` must not publish it
- [ ] Listing the captured folders reads one at a time (42 folders 17.2 s): read them at once
- [ ] Learning → skill
