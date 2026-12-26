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
- [x] The operator: "yes, write the 21 joins". The 21 pairs whose names match, whose other name is the same firm written
  differently and whose postcodes match: `bezalel mdm steward join --confirm` wrote 21 merge decisions on the hosted store under
  the registered rules `4ecc28f35bcd` (the same company survivorship as the repository's). Read back: 21 companies accepted, 21
  aliases, 180 source records and 63 identifiers unchanged (2026-12-26 16:53 ET)
- [ ] The duplicate reviews of those pairs close at the next load that reads their filings (507 still open after the joins)
- [ ] ~~The three pairs where a fund trust's records sit on its manager's company~~ deferred to data-gaps 48: the whole count and the cause are there
- [ ] The other pairs: a steward reads them, sorted by name similarity (never joined by a score)
- [ ] Learning → skill
