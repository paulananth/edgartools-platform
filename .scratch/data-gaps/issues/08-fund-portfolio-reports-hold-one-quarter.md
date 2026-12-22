# Fund portfolio reports hold one quarter

Type: task
Status: open
Kind: missing data
Blocked by: 01

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

N-PORT holds the 2026 second-quarter data set only: 14,416 reports. The source also names a pattern for later quarters, which finds no folder in either place. No fund's holdings can be compared over time. N-CEN holds four quarters.

**Question asked:** What are the distinct periods of fund portfolio reports and how many reports does each have? One period, 14,416; AutoOntology gave the store's own count.

## Checklist

- [ ] The operator decides how many quarters back; the provider publishes one file a quarter
- [ ] Captured and loaded, with the later quarters on the schedule
- [ ] Reports counted by quarter show no gap
- [x] A later quarter's value stands over an earlier one's, whatever order they were captured in (2026-12-22 12:07 ET): the 2026 second quarter ranked below
  the seven captured later, so the first quarter would have replaced it for a fund the third does not name
  (`test_the_quarters_rank_in_their_own_order` failed first: `['2026q2', '2026q1', '2026q3']`)
- [ ] The seven quarters' holdings: `sec.nport.security` names the 2026 second quarter alone; sized, then the operator decides
- [ ] Learning → skill
