# Companies with financials have no Company master

Type: task
Status: open
Kind: missing data
Blocked by: 03

Missing data first; a rule second. Read on the hosted store as the catalog reader, 2026-12-20.

3,658 companies with measures have no Company master, 3,586 after those set aside: 1,367,520 of 3,783,240 measure rows and 29,749,595 of 100,069,580 facts reach no Company. 3,587 of the 3,658 are in no captured submissions folder; the other 71 are, and were not mastered. It also empties their measures: of the 3,659 companies with "statement format unknown", 3,658 are these, because the format follows the industry on the Company record.
[The company masters' reload](../../fact-companies-without-master/issues/02-sec-company-reloaded-under-its-current-rules.md) is the rule side of it.

**Question asked:** How many companies with financial measures have no company master record for their CIK? 3,658; AutoOntology gave the store's own count. The audit's link questions on company facts, line items, measures and splits agree too.

It also costs answers (2026-12-25): of 3,800 filers reporting net income for fiscal year 2025, 109 have no Company
record, 12 of them with more than 1 billion US dollars of profit. One is among the ten most profitable, and the question
service once dropped it from that ten for having no name.

## Where the companies are

Read on the hosted store as the reader, 2026-12-26. 3,548 companies with line items and measures have no Company and are
not held back: 774,387 line item rows.

| Where their filing list is | Companies |
|---|---|
| `sec.submissions.company/named-20261224`, which row 1 of [the load list](43-one-ordered-load-list.md) reads | 48 |
| No captured folder a load reads | 3,500 |
| `sec.submissions.bulk/bulk-20261225/submissions.zip`, on this Mac | all 3,548 |

The `named` capture takes filers with a filing since 2026-07-01. These companies mostly stopped filing before it (the year
of the last figure each filed runs from 2012 to 2026, most from 2017 to 2025), so no load on the list adds 3,500 of them.
They can be captured from the bulk file with no SEC request.

## Checklist

- [x] The companies with an unknown statement format compared with those without a master: 3,658 of 3,659 are the same (2026-12-20 14:50 ET)
- [ ] The 71 captured ones: their stored reason read and carried into the company masters' reload, the rule side of this gap
- [x] Traced: the missing companies matched against every captured filing list and the bulk file (2026-12-26 18:08 ET)
- [x] Captured from the bulk file, no request sent: `sec.submissions.company/named-20261224-2`, 3,530 companies, 0 with no
  file: every company with line items or facts, no Company, not held back and not in `named-20261224` (30 of them have facts
  and no line items). On [the load list](43-one-ordered-load-list.md) (2026-12-26 18:20 ET)
- [ ] Loaded; the six failing Gold link tests on company facts pass
- [ ] Measures with an unknown statement format counted again
- [ ] Learning → skill
