# Most other names of a private fund find no fund

Type: task
Status: open
Kind: loader issue
Blocked by: 02

Read on the hosted store as the catalog reader, 2026-12-20.

17,310 of 22,089 other names point at a private fund no master holds, where the rules declare that most should. Only two months of Form ADV are loaded, while the five months to November sit in the bucket alone (ticket 02). Hypothesis: the funds are in those months.

**Question asked:** What share of fund other name rows have a fund_id that matches no mastered private fund? 78.36%; AutoOntology gave the store's own count.

## Checklist

- [ ] Settled after ticket 02's load: the share found against the declared share
- [ ] If still short, the cause from the names' own records (the fund identifier read, or the fund master's rule)
- [ ] The failing Gold link test on fund other names passes
- [ ] Learning → skill
