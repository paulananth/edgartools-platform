# Half the companies that file reports have no financials

Type: task
Status: open
Kind: missing data
Blocked by: 01, 03

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

Of 6,769 companies that filed a 10-K or 10-Q since July 2025, 3,329 have no line item. Company facts are captured for whoever filed on a captured day, each file holding the company's whole history. The daily folders run from 2016 to January 2018 and one later folder, so a company that began filing after that was never asked for. 7,681 companies have facts.

**Question asked:** How many companies filed a 10-K in 2025 or 2026 but have no company line items? 3,159; AutoOntology gave the store's own count.

## The audit's uncaptured days

The audit of 2026-12-26 names 2,214 due days of `company-facts/daily-*` with no folder, 2018-01-30 to 2026-12-24, each
under this ticket (`capture.yaml`, `known`). The history they would hold is in the bulk file `named-20261223`; only the end
of 23 December and the 24th are not. The count of facts with no company was not measured: the query ran out of time.

## Checklist


- [x] The operator's word on the provider requests: the provider's one bulk file of all company facts, or one file for each missing company — "yes" to the bulk company facts file, downloaded once (see 03) (2026-12-25 18:20 ET)
- [ ] Captured and loaded; line items and measures rebuilt
- [ ] The 6,769 counted again: each without line items has a stated reason (no facts held, or a form with no financial data)
- [x] The bulk company facts file is captured, no request sent: `company-facts/named-20261223`: 21,115 companies, none missing (2026-12-26 09:42 ET); its load is [on the load list](43-one-ordered-load-list.md)
- [ ] Facts filed 23 December after 17:31 ET and on the 24th: not captured. A SEC request, on the operator's word only
- [ ] The facts with no company counted after the load (29,749,595 on 2026-12-20)
- [ ] Learning → skill
