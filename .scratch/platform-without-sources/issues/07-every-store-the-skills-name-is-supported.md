# Every store the platform names is a store it supports

Type: task
Status: resolved
Blocked by: none

## Question

Skills and the onboarding description name PostgreSQL, MySQL and SQL Server; the silver writer supports PostgreSQL and
MySQL and refuses others, and silver specs' logical types map through a table named for PostgreSQL (`spec.POSTGRES`,
the config-only-tables map's fog). Make what the product says and what it supports one list, with one type mapping per
store.

## Parts

- [x] The supported stores stated once and read by the skills; the type mapping named for no store (2026-12-11 19:40 ET):
  - `control_contract.STORE_ENGINES` is the one list: rules on PostgreSQL, MySQL and SQLite; the Change Journal on PostgreSQL, MySQL and SQL Server; Bookkeeping, MDM, RDM and silver on PostgreSQL and MySQL. Each store refuses by it (`runs_on`): silver, RDM, mastering, the MDM init, Bookkeeping, the Change Journal and the Rules Database, which refused no database
  - `skills/data-platform/STORES.md`, "Which database each store runs on", shows the list, and `tests/unit/test_store_engines.py` holds the two equal; the data-platform engine choice and the data-operations description offer SQL Server for the Change Journal only
  - the silver types are store-neutral (ticket 10)
  - failing first: `tests/unit/test_store_engines.py` (no list to import); silver and mastering store tests on PostgreSQL (134) and MySQL (126, 8 skipped), 98 rules, store-list and silver writer tests pass; the unit, MDM and architecture run before the SQLite fix gave 4,528 passed and only the 9 rules tests that use SQLite failing
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered (2026-12-11 19:40 ET):
  - the Change Journal's own engine sets (its migrations and its frozen statements) refuse by the one list too
  - mdm-engineering, its storage adapters, sql-writer and data-onboarding TARGETS offer SQL Server for no store but the Change Journal
  - SQLite stays on the Rules row: it serves a throwaway Rules Database in tests, as STORES says
  - GoF "leave it"; 852 unit tests and the Change Journal store tests on PostgreSQL (15) and MySQL (14, 1 skipped) pass
- [x] Learning → skill: data-platform STORES, "Which database each store runs on" (2026-12-11 19:40 ET)
