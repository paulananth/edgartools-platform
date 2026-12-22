# Insider filings load in four parts

Type: task
Status: open
Owner: claude

## Question

Operator, 2026-12-22: "Nothing should take 4 hours to run". Four steps read the insider filings, and each has about 150K new ones
(counted by source, target, key and content on the hosted journal). At the load of 2026-12-17's pace on this Mac (5,929 files: people
22.7 min, silver 37, filing rows 19.6, trading symbols 6.8) they would take about 9.6, 15.6, 8.3 and 2.9 hours.

## Parts

- [x] Each step's deliveries in four parts of about the same documents (2026-12-22 18:45 ET): 24, 41, 41 and 58 folders, 164 in all, each in one
  part (`load_jobs.py --list`); `test_a_split_step_loads_every_dated_folder_once.py` holds it for every later day
- [x] Two parts may run together (2026-12-22 18:45 ET): `test_the_same_rows_delivered_by_two_deliveries_at_once_land_once` (silver) and
  `test_four_writers_creating_the_same_identifiers_at_once_leave_one_master_each` (mastering) hold it
- [ ] The first deliveries timed on the hosted store: what a bundle spends outside its own run (on 2026-12-17 a silver bundle took
  170 s and its run 58 s), and each step's total under 4 hours
- [ ] Learning → skill
