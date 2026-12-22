# A proxy statement's pay table replaces a company's net income

Type: task
Status: open
Kind: loader rule
Blocked by: none

Net income in `silver.company_line_item` is often in millions and unscaled, or a thousand times too large.

**Five whys.** The figure is wrong because it is the proxy statement's, not the annual report's. It is the proxy's because the build takes the
latest-filed copy, and a proxy is filed after the annual report. The proxy has a copy because its pay table tags net income. That copy is wrong
because the table is in millions or thousands and many filers do not scale the tag. The build reads it because it takes a figure from any form.

Measured on the hosted store, 2026-12-22: 5,766 net income figures of 1,397 companies come from a proxy statement; 2,397 of them, of 670
companies, differ from the company's own annual report, 557 of them for fiscal year 2025; 297 are out by 500 times or more.

## Checklist

- [x] The line-item build reads no fact of a Schedule 14A or 14C form. `test_a_proxy_statement_gives_no_figure` failed first (`Decimal('0.0000120000') != Decimal('12')`); the file's 16 tests pass (2026-12-22 08:04 ET)
- [x] Proved on nine real companies' filed facts (203,051) in a throwaway store: of 3,657 figures 29 change, all 29 came from a proxy and all 29 equal the annual report's; no year or value is lost (2026-12-22 08:04 ET)
- [x] Reviewed on three axes (risky-reviewer): Standards none, GoF leave it. Spec: the split build and the measures' year-end check still read every form. No proxy or information statement in the hosted store files a share count, and one states a split ratio, so neither changes a figure today (2026-12-22 08:04 ET)
- [ ] The hosted store's line items and measures built again under the rule, once it is on `main`: the loader's image refuses a store whose specs differ from its own
- [ ] The declared questions graded again on the rebuilt figures
- [x] Learning → skill: company-financials, "The time model" (2026-12-22 08:04 ET)
