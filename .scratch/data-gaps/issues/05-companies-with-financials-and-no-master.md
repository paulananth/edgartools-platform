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

## Checklist

- [x] The companies with an unknown statement format compared with those without a master: 3,658 of 3,659 are the same (2026-12-20 14:50 ET)
- [ ] The 71 captured ones: their stored reason read and carried into the company masters' reload, the rule side of this gap
- [ ] Loaded with ticket 03's capture; the six failing Gold link tests on company facts pass
- [ ] Measures with an unknown statement format counted again
- [ ] Learning → skill
