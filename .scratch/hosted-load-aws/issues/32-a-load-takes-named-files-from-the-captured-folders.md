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
- [x] Deployed (`db2b9266`) and run on AWS for that one file: succeeded, 11 min 12 s (2026-12-08 09:26 ET)
- [x] Read back from Gold: 437 line items and 760 measures, every row linked to its Company, fiscal years 2007 to 2025 (2026-12-08 09:26 ET)
- [ ] Feed the names from `silver.report_filing` (step 2)
- [ ] A run of named files is recorded as the step's `done` line: `--catalog-status` must not publish it
- [ ] Listing the captured folders reads one at a time (42 folders 17.2 s): read them at once
- [x] Loading speed measured on AWS: 69 new files, 144.3 MB, run 1.2 min (executions `aws-20261208-1140-speed`) (2026-12-08 11:45 ET)
- [ ] A refused task (vCPU limit) fails the load machine with `States.Runtime` instead of saying so
- [ ] Day folders hold one bundle each, so a full load runs one bundle at a time
- [ ] Learning → skill

## The AWS run, step by step (one file, 4.1 MB)

| Step | Seconds |
|---|---|
| Start the task, readiness | 64 |
| Limits, list the folders, give lanes | 36 |
| Load the file | 21 |
| Between the load and the finish | 14 |
| Lookups (nothing changed) | 1 |
| Rebuild line items and measures (every company held) | 125 |
| Links, whole | 365 |
| Mirror refresh, stop the task | 46 |

Links ran whole: its skip needs the same inputs and day as its last build, and the load before this one mastered
records and failed before its finish (inferred, not checked on the store).

## Loading speed (70 files named, no finish)

Run, measured: about 1 s a file, 2 MB a second, sampled peak 2.21 GB. The step took 97 s, the execution 4 min 24 s.
Read early, with the facts tables small; speed at full size is not measured.

Captures on the Mac, measured: 28,654 company files (60.8 GB), 7,593 distinct (15.1 GB), one a company, so repeats are
identical. The fewest day folders found that hold every company: 212 of 285 (49.9 GB).

A full load, estimated: new files 2.1 h; a fixed cost of about 10 s a folder (another step's figure) adds 0.6 h for 212
folders; the upload at the measured 10 MB a second about 1.4 h; the finish at full size is unmeasured.

Fargate on-demand quota: 30 vCPU. A start soon after a failed run was refused for it (the stopping task likely
counted; inferred). One of the 71 names given first was the daily index, which the load refused, loading nothing.
