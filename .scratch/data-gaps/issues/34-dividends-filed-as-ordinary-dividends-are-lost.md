# Dividends filed as ordinary dividends are not read

Status: resolved

The `dividends_paid` line item does not try `us-gaap:PaymentsOfOrdinaryDividends`, so a company that files its
dividend under it has no dividend figure and reads as paying none. Measured 2026-12-24 on the local store: of 106
companies with over 1 billion US dollars of fiscal 2025 net income and no dividend figure, 18 filed that concept.
Some others file only a total in the equity statement.

## Where it goes

Last, after the common-stock concept and all dividends. The taxonomy's own definitions, read from the captured company
facts: `PaymentsOfDividends` is distributions and dividends to common, preferred and noncontrolling holders;
`PaymentsOfOrdinaryDividends` is ordinary dividends to the same holders, so the narrower of the two. Last place fills only
a year no other concept does. On the hosted store (reader login, 2026-12-24, annual periods, latest filed copy): 1,677
company years file it, 1,283 of them (175 companies) file neither other concept. Where both it and the total are filed
they differ in 88 of 182 years, so it never replaces one. Company-financials research 01 (#926, not merged) lists
the other two only; the outside standard here is the US GAAP taxonomy.

## Checklist

- [x] Where the concept belongs in the order: research 01 and the taxonomy's definitions (above) (2026-12-24 23:17 ET)
- [x] The map tries it: the new test failed first (no concept chosen for the year filing only ordinary dividends), then
  passed with the 48 line item and measure tests (2026-12-24 23:17 ET)
- [x] The hosted store holds the new map and its figures are rebuilt: 43 minutes, 3 workers, no row refused; 1,244
  company years of 174 companies gained a dividend figure and no filled figure changed (same fingerprint before and
  after); of 492 companies with over 1 billion US dollars of fiscal 2025 net income, 97 have none, 19 filled by this
  concept (2026-12-25 00:27 ET)
- [ ] ~~The published crosswalk of `financial-line-items` lists the concept~~ deferred to 37: version 1 already lacks two
  revenue concepts of ticket 32; a version 2 adds all three
- [x] Learning → skill: company-financials names the map file for the lists (research 01 was never merged) and no longer
  says a test holds the crosswalk, and cites no unmerged research (2026-12-24 23:17 ET)
