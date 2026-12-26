# The published line item crosswalk lacks three concepts

Status: open

`financial-line-items` version 1's crosswalk does not list `SalesRevenueGoodsNet` and `SalesRevenueServicesNet` for
revenue, or `PaymentsOfOrdinaryDividends` for dividends paid, which `line-items.yaml` tries. The build reads the code
set's codes and periods only, so no figure depends on it.

## Checklist

- [x] A version 2 of the code set lists all three, and the two specs that pin the version name it (2026-12-26 08:33 ET)
- [x] A test holds the crosswalk equal to the concepts the map tries (`test_the_line_item_crosswalk_is_the_map.py`; on version 1 it
  failed: the three concepts in the map and not in the crosswalk) (2026-12-26 08:33 ET)
- [x] The repo keeps version 2 alone, and a reload replaces the version a store holds: `test_rdm_reload_postgres.py` failed on the reload before (`financial-line-items 2 must supersede 1`); 1,197 contract and architecture tests passed (2026-12-26 09:37 ET)
- [ ] Version 2 published to the hosted RDM and the two specs registered, with the next line item rebuild
- [x] Learning → skill: company-financials, "The line items are an RDM code set": a test holds the crosswalk equal to the
  concepts the map tries (2026-12-26 08:33 ET)
