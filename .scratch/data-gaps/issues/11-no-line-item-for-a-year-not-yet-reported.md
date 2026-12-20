# A year not yet reported has no line items

Type: task
Status: open
Kind: loader issue
Blocked by: none

Loader issue: a rule. Read on the hosted store as the catalog reader, 2026-12-20.

11 companies have line items for fiscal years 2027 to 2031: 414 rows, 409 of them empty with the reason "no concept filed". A fact that looks ahead opens a fiscal year, and every standard line item is then written for it. "The latest fiscal year" of those companies is a year that has not happened.

**Question asked:** How many company line items have a fiscal year after 2026 or before 1990? 851; AutoOntology gave the store's own count. 414 of them are after 2026.

## Checklist

- [ ] A failing test: a company whose only fact of a year looks ahead gets no row for that year
- [ ] A fiscal year exists only when an annual or quarterly report covers it
- [ ] Rebuilt; no line item or measure after the latest reported year
- [ ] Learning → skill
