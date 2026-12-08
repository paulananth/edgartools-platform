# Split ratios against share counts (measured 2026-12-08)

`profile_splits.py` over the captured company facts on one machine: 7,593 companies, 7,424 with share counts, 35 s.
A restatement is one period's share count changing between two filed copies. A tagged event is one ratio whose tagged
dates lie within 200 days. A ratio is confirmed when a restatement near its date is within 2% of it, or of its inverse.

| Tagged events | Above 1 | Below 1 |
|---|---|---|
| Confirmed, ratio is new per old | 397 | 735 |
| Confirmed, ratio is stated old per new | 141 | 13 |
| Contradicted (restated, by nothing near it) | 381 | 465 |
| Uncheckable (no period filed on both sides) | 179 | 140 |

- 2,551 tagged events in 1,502 companies; another 100 have a ratio of 1 or not positive.
- 1,286 confirmed in 896 companies; 1,124 of them agree in 3 or more periods, 95 in one only.
- Confirmed ratios run from 0.0001 to 3,000, at most 6 decimal places.
- Restatements by a clean factor in 3 or more periods: 2,158 in 1,559 companies; 914 have a matching tag, **1,244 do
  not** (998 downward, 246 upward; 821 of them in 6 or more periods; 319 in companies that tag some other split).
- Limits: 264 company/ratio pairs became several events, so some contradicted ones may be one split tagged again
  (not checked); an untagged restatement is not proven to be a split; a split no filing restates is invisible.

Reading: the tag alone would adjust wrongly (direction and false tags) and would miss more than half of the share
restatements found. The filer's restated share counts are the stronger evidence; the tag dates and names the event.
