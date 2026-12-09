# A silver table built from other silver tables is declared in its spec

Type: task
Status: resolved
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
- A `build.lookups` entry reads named fields of each key's master from MDM by the key's Dataset Contract
  (`source_code`, `fields`, `keys: {table, column}`). Used by ticket 04.
- A unit that names no `build` (only `silver` and `reads`) runs its table's declared build. `BUILDS`, `SOURCES` and the
  `if build ==` chain keep only the tables not yet moved: tickets 02 to 04 each remove their own entry, and ticket 04
  removes what is left.

## Parts

- [x] Failing test first: a spec with a two-step build over invented rows lands the expected rows; failed before the change (the spec checker refused the unknown key `build`; `silver_writer.derived` did not exist), passes after (`tests/integration/test_silver_derived_build_postgres.py`) (2026-12-09 16:34 ET)
- [x] Spec `build` section and its checker: refuses a `{name}` that is no read, value or lookup, a table named by its schema, a name used twice, more than one statement, an unused read, an unknown type and a row of the wrong width (`tests/unit/test_silver_derived_build.py`, 13 tests); a table named bare is found nowhere at run time, since the build runs with no schema on its search path (integration test) (2026-12-09 16:34 ET)
- [x] Generic derive path: the worker runs a declared build from the unit's `silver` and `reads`, refuses a read the build does not declare and a table with no build; receipt and floor unchanged for the Python builds (`test_silver_derive_worker_postgres.py`, split, line-item and measure tests: 75 passed) (2026-12-09 16:34 ET)
- [x] `build.lookups` across stores: keys read from a declared table, each key's master fields joined, a key with no master left out, refused with no MDM store; tested with the master read replaced by an invented answer (the MDM read itself is `mastering.reads`, already tested) (2026-12-09 16:34 ET)
- [x] `rules check --source sec.company-facts` ok; target-manifest, silver-writer and land tests pass; the two storage-adapter files pass on PostgreSQL (13); no table moved (2026-12-09 16:34 ET)
- [x] Values from a rules file: `from: {file, at}` beside the spec is read when the spec file is, so the registered spec holds the values (unit test) (2026-12-09 16:34 ET)
- [x] Review fixes: a build that reads any table it does not declare is refused at run time from PostgreSQL's own plan (`EXPLAIN (VERBOSE)`), whatever the name's spelling (another schema, a catalog table bare or named, an escaped schema: 4 cases, each failing with the guard switched off); a binary float is refused as a value; an empty master field is no value, as `from_company` reads it; `rebuild` builds the declared tables too, each after the derived tables it reads (2026-12-09 16:37 ET)
- [ ] ~~`rules check` refuses a bare undeclared table, a step cycle and a forward step reference~~ deferred: `rules check` has no database to plan the SQL against; these are refused at run time (the plan guard, and PostgreSQL itself for an unknown step), before any row lands
- [x] Learning → skill: data-onboarding TARGETS says a derived table declares its `build` in its spec (2026-12-09 16:34 ET)

## Answer

A silver spec may hold `build`; `edgar_warehouse/silver_writer/derived.py` checks it, renders it and runs it, and a
`silver.derive` unit that names no `build` runs its table's declaration. The Python builds stay until tickets 02 to 04
move each table. The derive steps were already declared in the company-facts target; ticket 05 now says so.
