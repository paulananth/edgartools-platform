# Company facts reads the `spac` taxonomy

Status: in progress

A filer's facts file that uses a taxonomy with no table is refused whole (`lookup_missing`), so one new taxonomy
stops the bundle and every filer in it waits. The SEC's `spac` taxonomy is one: 4 of the captured daily
company-facts files use it, out of 28,645 with `us-gaap` facts, and it is the only one without a table.

- [x] Root cause (2026-12-22 21:19 ET): load `local-20261222` stopped `company-facts-part-8` on a file of `daily-20261208` that files
  `dei`, `ffd`, `spac` and `us-gaap`; a count of taxonomies over every captured daily folder found no other unknown one
- [x] `spac` has its table, its shape check and its line in the reference list (2026-12-22 21:19 ET):
  `test_company_facts_reading.py` failed first without it and passes
- [ ] ~~The refused delivery loads~~ deferred to 39: the next batch takes it, being a file no load has recorded
- [x] Learning → skill (2026-12-22 21:19 ET): none: the rule to add a table is in the company-financials skill and held here
