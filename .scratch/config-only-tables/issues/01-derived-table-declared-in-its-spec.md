# A silver table built from other silver tables is declared in its spec

Type: task
Status: resolved
Blocked by: none

## Question

Today `workers/silver_derive.py` holds `BUILDS` and `SOURCES` dictionaries and calls Python per table. Make the build
a declaration in the table's silver spec, read by one generic path, so tickets 02 to 04 only move content.

## Rulings

- The platform is database neutral (operator, 2026-12-09: "We should not be putting any pg related information in rules
  or I'm the system. Platform must be database neutral"). A first version held PostgreSQL SQL and settings in the spec;
  it was stopped before merging.
- The build is a structured declaration, not SQL text (operator, 2026-12-09, asked "standard SQL or structured
  declaration": "Structured declaration"): the query is data, which the code compiles for the store it runs on.

## Design as built

- The spec's `build` holds `reads`, `values` (single values and small tables, typed by logical types; a rules file
  beside the spec may hold them, `from: {file, at}`, read when the spec file is), `lookups` (each key's master fields,
  read from MDM by its Dataset Contract), `steps` (named queries; `recursive: {start, then}` for one that reads itself)
  and `select`. A query is `from`, `join`, `where`, `group_by`, `having`, `distinct` and `columns` (a list, in order); an
  expression is a column, a value, or one named operation (arithmetic, comparison, logic, case, cast, abs, round,
  coalesce, aggregates, windows, exists, in). `silver_writer/derived.py` documents the grammar.
- The spec checker refuses, with no store: a source that is no read, value, lookup or earlier step (so an undeclared
  table, a catalog table, a later step and any cycle), an unknown alias or column, an unknown operation, a binary float,
  output columns that are not the table's, and anything declared but never read.
- SQLAlchemy compiles the declaration for the silver store (PostgreSQL or MySQL); there is no SQL text in a rules file.
- A `silver.derive` unit that names no `build` (only `silver` and `reads`) runs its table's declaration; `rebuild`
  builds declared tables after the derived tables they read. The worker's receipt and floor are written in SQLAlchemy.
- `BUILDS`, `SOURCES` and the `if build ==` chain keep only the tables not yet moved: tickets 02 to 04 each remove their
  own entry, and ticket 04 removes what is left, with the PostgreSQL-only SQL of `edgar_warehouse/financials/`.

## Parts

- [x] Failing test first: a declared build over invented rows lands the expected rows; failed before the change (the spec checker refused the key `build`; `silver_writer.derived` did not exist), passes after on PostgreSQL and MySQL (`tests/silver_storage/test_derived_build.py`, 10 tests on each store through `adapter_test.sh`) (2026-12-09 16:57 ET)
- [x] The spec checker refuses an undeclared or catalog table, a later step, an unknown alias, column or operation, a float, a wrong column list, a duplicate name and an unused declaration; a recursive step must give its start's columns (`tests/unit/test_silver_derived_build.py`, 22 tests, no store) (2026-12-09 16:57 ET)
- [x] The declaration compiles for both stores silver supports (unit test per dialect) and runs on both: steps, values, a window, a case, a recursive step, a left-joined lookup (both-store tests) (2026-12-09 16:57 ET)
- [x] Generic derive path: the worker runs a declared build from the unit's `silver` and `reads`, refuses a read the build does not declare and a table with no build; `rebuild` builds a declared table; receipt and floor in SQLAlchemy; the Python builds' tests pass (derive worker, split, target manifest, silver writer, land: 138 passed) (2026-12-09 16:57 ET)
- [x] `build.lookups` across stores: keys read from a declared table, each key's master fields joined, an empty field is no value, a key with no master left out, refused with no MDM store; the master read replaced by an invented answer in the test (the MDM read is `mastering.reads`, already tested) (2026-12-09 16:57 ET)
- [x] Values from a rules file: `from: {file, at}` beside the spec is read when the spec file is, so the registered spec holds the values (unit test) (2026-12-09 16:57 ET)
- [x] Review fixes: a read column its spec does not hold is refused when the build compiles; a non-finite or unreadable decimal and a non-boolean `left` are refused; one test builds every operation for both stores, so the checker and the compiler cannot drift; the rows stream to the writer; where a store keeps silver is decided once (`tables.silver_schema`) (2026-12-09 17:01 ET)
- [x] Learning → skill: data-onboarding TARGETS says a derived table declares its build in its spec as data, never SQL text (2026-12-09 16:57 ET)

## Answer

A silver spec may hold `build`, a query written as data; `silver_writer/derived.py` checks it with no store and compiles
it for PostgreSQL or MySQL through SQLAlchemy. Nothing in a rules file names a database. The Python builds stay until
tickets 02 to 04 move each table; the derive steps were already declared in the company-facts target (ticket 05 says so).
