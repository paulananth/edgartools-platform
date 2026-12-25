# The published line item crosswalk lacks three concepts

Status: open

`financial-line-items` version 1's crosswalk does not list `SalesRevenueGoodsNet` and `SalesRevenueServicesNet` for
revenue, or `PaymentsOfOrdinaryDividends` for dividends paid, which `line-items.yaml` tries. The build reads the code
set's codes and periods only, so no figure depends on it.

## Checklist

- [ ] A version 2 of the code set lists all three, and the specs that pin the version name it
- [ ] A test holds the crosswalk equal to the map's concepts
- [ ] Learning → skill
