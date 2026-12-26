# Fund portfolio reports hold one quarter

Type: task
Status: open
Kind: missing data
Blocked by: 01

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

N-PORT holds the 2026 second-quarter data set only: 14,416 reports. The source also names a pattern for later quarters, which finds no folder in either place. No fund's holdings can be compared over time. N-CEN holds four quarters.

**Question asked:** What are the distinct periods of fund portfolio reports and how many reports does each have? One period, 14,416; AutoOntology gave the store's own count.

## Holdings with no Security, by report period

Read on the hosted store as the reader, 2026-12-26: 1,312,868 of 32,638,140 holdings have no Security, on 158,360 record
keys never mastered from `sec.nport.security.v2`.

| Report period | Holdings | With no Security |
|---|---|---|
| 2024-12-31 | 3,897,462 | 383,921 |
| 2025-03-31 | 3,938,039 | 309,999 |
| 2025-06-30 | 4,033,107 | 242,191 |
| 2025-09-30 | 4,016,178 | 170,324 |
| 2025-12-31 | 4,032,732 | 112,531 |
| 2026-03-31 | 4,040,731 | 60,000 |
| 2026-06-30 | 4,374,035 | 15,112 |
| 2026-09-30 | 4,305,856 | 18,790 |

The older quarters' holdings are loaded and their Securities are not: a Security held only in an older quarter is in no
master. 2,697 of the keys are identifiers a Security already holds, so those lack only the link. The lookup size limit that
held this back is gone (hosted-load-aws 27). Time for row 9 over every quarter: not measured.

## Checklist


- [x] The operator decides how many quarters back: all six older quarters captured, October 2024 to March 2026, loaded one quarter's file after another ("agreed" to that recommendation) (2026-12-25 18:34 ET)
- [ ] Captured and loaded, with the later quarters on the schedule
- [x] Reports counted by quarter show no gap: asked of AutoOntology: portfolio reports held for every calendar quarter from 2024 Q3 to 2026 Q2, about 9K to 14K each; 2026 Q3 is still being filed (2026-12-25 21:42 ET)
- [x] A later quarter's value stands over an earlier one's, whatever order they were captured in (2026-12-22 12:07 ET): the 2026 second quarter ranked below
  the seven captured later, so the first quarter would have replaced it for a fund the third does not name
  (the order test failed first: `['2026q2', '2026q1', '2026q3']`)
- [x] An older quarter or month can never outrank a newer one (operator, 2026-12-22: "This can not happen dq needed"; 2026-12-22 12:11 ET): every load checks it
  for every source before it writes, and refuses with the delivery's name (`load_jobs.py`, `out_of_order`;
  `test_an_older_quarter_that_ranks_above_a_newer_one_refuses_it`). On the real captures: 23 sources, 11 with periods, none out of order
- [ ] After the load: no fund or registrant holds a value from an older quarter than the newest that names it, counted on the store
- [x] The seven quarters' holdings: `sec.nport.security` takes every quarter's file held, the second quarter once; about 5KK rows and 1.3 GB a quarter, all of them on the operator's word (`test_holdings_are_loaded_for_every_quarter_held_each_once` failed first: the six older quarters left out) (2026-12-25 18:43 ET)
- [x] An older quarter never stands over the securities the store holds: the six older quarters rank below the second quarter's 739798, listed oldest first (`test_an_older_quarter_never_stands_over_the_securities_the_store_holds` failed first: review found their captured ranks above it, and a normal load never ranks the second quarter again) (2026-12-25 18:43 ET)
- [ ] Securities mastered from the older quarters: row 9 of [the load list](43-one-ordered-load-list.md) reads every quarter
- [x] The six older quarters load on six lanes (operator: "use all lanes"): one subpipeline each, `concurrent: true`; six files can use no more than six (`test_the_older_holdings_quarters_load_on_their_own_lanes.py` failed first: none had its own lane; a writer test holds two upserts at once) (2026-12-25 19:26 ET)
- [x] No filing is in two quarter files: 107,197 filings across the eight files the load takes, 107,197 distinct (counted on the captured files) (2026-12-25 19:32 ET)
- [x] A quarter listed by name counts as captured: the load refused all six, left out of the pattern so as to be listed (`test_a_folder_listed_by_name_and_left_out_by_the_pattern_is_held` failed first: `['2025q1'] == []`) (2026-12-25 19:53 ET)
- [x] Each quarter states the memory it takes (1.7 GB; one quarter measured at 1.62 GB), so no more start than the machine holds: six started at once on 5.9 GB and one was killed (`test_each_states_the_memory_a_quarter_takes` failed first: `assert None == 1.7`) (2026-12-25 20:36 ET)
- [x] Holdings of the six older quarters loaded on the hosted store from this machine: run local-20261225-3 finished all six parts on 2026-12-25 (2026-12-25 21:42 ET)
- [x] A forced load keeps the periods' order: it ranked deliveries as listed, so the 2026 second quarter, listed first, ranked below every older quarter; `test_a_forced_load_keeps_the_order_of_the_periods_however_they_are_listed` failed first (`['2026q2', ...] == ['quarterly-2026q1', ...]`), 209 load job tests pass; data-operations HOSTED-LOADS, forced loads (2026-12-26 05:17 ET)
- [x] A forced load keeps every bundle of an older delivery below every bundle of a newer one: a delivery takes one place for each
  bundle and a forced load steps one place a bundle, not one second (`test_a_forced_load_keeps_every_bundle_of_an_older_delivery_below_the_newer_one`
  failed first: `assert 2026122617000100000 < 2026122617000000001`; on this machine's captures 4,634 of 100,000 places, counted in 10 s)
  (2026-12-26 08:28 ET)
- [x] Why holdings with no Security rose from 15,151 to 1,312,868: the older quarters' Securities are not mastered (2026-12-26 17:50 ET)
- [ ] Learning → skill
