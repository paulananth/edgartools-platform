# The possible-duplicate reviews, sorted

Type: task
Status: open
Kind: identity
Blocked by: a decision on which pairs to join

**Operator, 2026-12-26:** "sort the 507 possible duplicates". Read on the hosted store that day as the reader. Every open
`possible_same_master` review is a Form ADV filing that quotes an LEI whose company is another one (`iapd-adv-lei-and-name`):
507 records, 327 pairs of companies. Nothing was changed.

"Same postcode" compares the first five characters of the two records of one pair. A shared office is no proof: affiliates
share one.

| Why the rule did not join them | Records | Pairs | Same postcode | Different | None on one side |
|---|---|---|---|---|---|
| Names agree; another record of one company has another name | 66 | 31 | 28 | 3 | 0 |
| Names differ only in legal form or punctuation | 83 | 45 | 36 | 6 | 3 |
| One name contains the other | 63 | 44 | 31 | 10 | 3 |
| Names differ otherwise (translations, renames and affiliates, mixed) | 200 | 151 | 72 | 37 | 42 |
| Two SEC filer numbers, same name | 43 | 30 | 21 | 7 | 2 |
| Two CIK or CRD numbers, different names | 11 | 7 | 5 | 2 | 0 |
| Two advisers quote different identifiers, or a later record answered | 6 | 4 | 4 | 0 | 0 |
| The filing's CIK belongs to another company, so it was left off | 35 | not counted | | | |

A random sample of names in "differ otherwise" held a fund and its manager, so that group is not safe to join by rule.

## Checklist

- [x] Every open review sorted by why it was not joined, with names sampled from each group and postcodes compared (2026-12-26 16:44 ET)
- [ ] The operator rules which pairs a data steward joins (`bezalel mdm steward join`)
- [ ] Learning → skill
