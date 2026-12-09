# A silver table built from other silver tables is declared in its spec

Type: task
Status: open
Blocked by: none

## Question

Today `workers/silver_derive.py` holds `BUILDS` and `SOURCES` dictionaries and calls Python per table. Make the build
a declaration in the table's silver spec, read by one generic path, so tickets 02 to 04 only move content.

## Design to implement

- The spec gets a `build` section: `reads` (silver tables), `steps` (ordered named SQL steps, each a `WITH` step), a final
  `select`, and `values` (named small tables and numbers read from a rules file, rendered as typed `VALUES`).
  A step names only the declared reads and earlier steps. The rules checker refuses any other table.
- `silver.derive` takes the table name; it reads the spec, runs the query once, lands the table (rebuilds whole, as
  today), writes the receipt and runs the empty-source floor, as `_floor` and `_receipt` do now.
- A `build.lookup` declares a value read from another store per key (the measure's company statement format from the
  Company master): store, kind, field, key column. Used by ticket 04.
- `BUILDS`, `SOURCES`, `_make` and the `if build ==` chain are deleted; the unit's input names the table.

## Parts

- [ ] Failing test first: a spec with a two-step build over invented rows lands the expected rows (fails today: no `build` section)
- [ ] Spec `build` section and its checker (`rules check` refuses an undeclared table, a step cycle, a missing `values` name)
- [ ] Generic derive path, receipt and floor unchanged in behaviour
- [ ] `build.lookup` across stores, tested with an invented Company master
- [ ] `rules check` and the silver-spec tests pass; no table moved yet
- [ ] Learning → skill: data-onboarding TARGETS gets the `build` section; or "none"
