# Statutory corporate tax rates are silver facts that name RDM country codes

Type: task
Status: open
Blocked by:

## Question

`corporate-tax-rates` is an RDM code set of about 4,000 rows: 146 countries, each with one row per year holding the rate. The operator ruled (2026-12-03: "corporate-tax-rates is a fact but it ties with RDM data") that the rates are facts, so they belong in silver; the country is reference data and stays in RDM. The financials builder (`edgar_warehouse/financials/measures.py`, `tests/integration/test_company_measure_silver.py`) reads the rates from RDM today.

## Checklist

- [x] The country code set is ticket 38's `iso-3166-countries` (one set, not two), published (2026-12-03 10:54 ET); this ticket reads it
- [ ] ~~RDM country code set:~~ built once, in ticket 38: one code per country with its label and authority, no rates (a set that passes the five tests of RDM spec 1.1); a new approved version, published
- [ ] Silver table of statutory rates: one row per country code and year, the rate as an exact decimal, its source and edition; spec, reader from the retained OECD table, quality check that every country code is in the RDM set
- [ ] The financials builder and its test read the rates from silver and the country from RDM
- [ ] ~~The `corporate-tax-rates` code set~~ retired (`rdm retire`) once nothing reads it, with the OECD licence terms read first (needs the operator's permission for the request)
- [ ] Finding (2026-12-03 12:56 ET, operator: "Ticket 37: do you give permission to read the OECD licence terms? Yes"): the one request, to the OECD terms and conditions page, was refused (HTTP 403, a bot check); not retried. The terms need another route: the operator supplies them, or names another OECD page to ask for
- [ ] The OECD licence terms recorded in the providers file
- [ ] Learning → skill: company-financials says where the rates live, or "none"
