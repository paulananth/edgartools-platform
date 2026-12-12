# The catalog's data products are configuration

Type: task
Status: resolved
Blocked by: none

## Question

`edgar_warehouse/rules/catalog.py` names the fundamentals product's tables (`FUNDAMENTALS`: `company_fact`,
`company_line_item`, ...). Declare each data product in configuration beside the sources that fill it, so the publisher
names no table; the published catalog is unchanged (its plan's counts).

## Parts

- [x] Data products declared in configuration; `catalog.py` names no table; `rules catalog plan` gives the same products (2026-12-11 19:14 ET):
  - `sources/catalog-products.yaml` declares the three products (a domain's master and its datasets, or named tables with their input ports) and the display words; each named table is a member of its product's domain; no file, no product
  - `FUNDAMENTALS`, `_VISIBLE_WORDS` and the products written in code are gone from `rules/catalog.py`
  - `rules catalog plan` before and after: the products equal (company_master 8 tables, security_master 5, company_fundamentals 5); every other part equal but the rules digest, which counts the new file
  - failing first: `tests/unit/test_catalog_products.py` (4 of 4); 111 catalog tests pass
- [x] Review (reviewer, Standards, Spec and GoF) answered: the products and every plan count equal on its own run; a products file that is not a mapping, or a product naming a domain the catalog does not publish, is refused (`test_a_products_file_that_is_not_a_mapping_or_names_an_unknown_domain_is_refused`: an `AttributeError` and no error before); the file is no rules document (`files.documents` reads `*/source.yaml`), counts in the rules digest and ships in the bundle; GoF "leave it" (2026-12-11 19:14 ET)
- [x] Learning → skill: data-catalog, step 2 (a product is declared beside its sources, in `sources/catalog-products.yaml`); openmetadata names the file (2026-12-11 19:14 ET)
