# The silver specs' types have a store-neutral name

Type: task
Status: resolved
Blocked by: none

## Question

The silver spec's logical types are checked and mapped by `spec.postgres_type` and its `POSTGRES` table
(`edgar_warehouse/silver_writer/spec.py`): a PostgreSQL name for a store-neutral job, found under the database-neutral
rule on the config-only-tables map. Give the check a store-neutral name and each store its own mapping, without changing
any table (each store's created tables compared before and after).

## Parts

- [x] The logical types checked under a store-neutral name; one mapping per store; every store's tables unchanged (2026-12-11 19:40 ET):
  - `spec.silver_type` and `SILVER_TYPES` give store-neutral names (`json`, `binary`, `double` where PostgreSQL says `jsonb`, `bytea`, `double precision`); the PostgreSQL table builder spells those three its own way (`silver_writer/database.py`, `POSTGRES`), the SQLAlchemy types serve both stores (`tables.py`)
  - failing first: `tests/unit/test_silver_writer.py::test_types_land_as_their_silver_type_and_an_unknown_type_is_refused` (no `silver_type`); the PostgreSQL tables are unchanged, read back by `tests/integration/test_silver_writer_postgres.py`'s catalog types and the silver store tests on both stores
- [x] Learning → skill: data-platform STORES says a silver type is store-neutral and each store spells it (2026-12-11 19:40 ET)
