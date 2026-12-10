# The catalog's data products are configuration

Type: task
Status: open
Blocked by: none

## Question

`edgar_warehouse/rules/catalog.py` names the fundamentals product's tables (`FUNDAMENTALS`: `company_fact`,
`company_line_item`, ...). Declare each data product in configuration beside the sources that fill it, so the publisher
names no table; the published catalog is unchanged (its plan's counts).

## Parts

- [ ] Data products declared in configuration; `catalog.py` names no table; `rules catalog plan` gives the same products
- [ ] Learning → skill: data-catalog (a data product is declared beside its sources)
