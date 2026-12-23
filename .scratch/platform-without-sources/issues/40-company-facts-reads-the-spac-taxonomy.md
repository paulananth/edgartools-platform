# Company facts reads any taxonomy

Status: in progress

A filer's facts file using a taxonomy with no table was refused whole (`lookup_missing`), so one new taxonomy
stopped its bundle and every filer in it. Operator, 2026-12-22: "so adding new taxonomy should not need a pr it must
be in a skill and has a script generic". `company_fact` already walks every taxonomy, and nothing read the
per-taxonomy tables or the list, so both are removed: there is nothing to add, and no script to add it with.

- [x] Root cause (2026-12-22 21:26 ET): load `local-20261222` stopped `company-facts-part-8` on a file of `daily-20261208` that files
  the SEC `spac` taxonomy; 4 captured daily files use it
- [x] The list, its lookup table, the per-taxonomy tables and their shape checks are gone (2026-12-22 21:26 ET):
  `test_company_facts_reading.py` passes, its invented-taxonomy case failing on the old rules
- [x] A taxonomy, concept or `units` of the wrong shape is still refused (2026-12-22 21:26 ET): the shape cases of the same test
- [ ] ~~The refused delivery loads~~ deferred to 39: the next batch takes it
- [x] Learning → skill (2026-12-22 21:26 ET): company-financials, "Reading company facts": no list of taxonomies
