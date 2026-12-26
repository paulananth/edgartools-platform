# A year not yet reported has no line items

Type: task
Status: resolved
Kind: loader issue
Blocked by: none

Loader issue: a rule. Read on the hosted store as the catalog reader, 2026-12-20.

11 companies have line items for fiscal years 2027 to 2031: 414 rows, 409 of them empty with the reason "no concept filed". A fact that looks ahead opens a fiscal year, and every standard line item is then written for it. "The latest fiscal year" of those companies is a year that has not happened.

**Question asked:** How many company line items have a fiscal year after 2026 or before 1990? 851; AutoOntology gave the store's own count. 414 of them are after 2026.

## Checklist

- [x] A failing test: an annual fact ending after its filing opened a year of 23 empty line items; `test_one_row_per_company_line_item_and_fiscal_year` gave 138 rows, not 115, before the fix (2026-12-20 15:06 ET)
- [x] A period that had not ended when it was filed opens no fiscal year (`annual_end`); line item and measure tests 25 passed, split build 6 passed on PostgreSQL and MySQL (2026-12-20 15:06 ET)
- [x] The changed spec registered on the hosted store: `sync_store.py` reports the hosted store in step with main at 03329c9a1 (2026-12-25 21:42 ET)
- [x] The 437 rows before 1990 stay: 12 companies, 21 amounts, each on or before its filing and filed more than ten years after its period: a period a filing reported, which the rule keeps (read on the hosted store as the catalog reader) (2026-12-20 15:06 ET)
- [x] A figure filed before its period ended gives no line item: the guard covered opening a year, not choosing a figure. `test_a_figure_filed_before_its_period_ended_is_no_figure` failed first (`Decimal('9.0000000000') != None`); the measures' two-annual-periods check read it too (`test_a_gap_where_the_year_end_moved_is_a_changed_fiscal_year` failed first: "fiscal year changed" for a missing year) (2026-12-25 22:00 ET)
- [x] Rebuilt; no line item or measure after the latest reported year: finishing step of run local-20261225-5 (links and derived both succeeded, 122.6 min); on the hosted store 2,213,612 line items and 3,849,760 measures, none with a fiscal year after 2026, and no line item's period ends after its filing date (it was 20) (2026-12-26 04:16 ET)
- [x] Learning → skill: company-financials, a period not ended when filed opens no fiscal year (2026-12-20 15:06 ET); a figure filed before its period ended is no figure, in line items and measures alike
