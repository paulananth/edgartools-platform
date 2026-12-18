# The profiler reads any supported database

Type: task
Status: resolved
Blocked by: none

## What to build

`skills/data-profiling/scripts/profiling/inputs.py` attaches a database input through DuckDB as PostgreSQL (an address starting `postgres://` or `postgresql://`) or SQLite, and reads nothing else. The platform is database neutral: MySQL and SQL Server stores cannot be profiled, and the PostgreSQL attach lists the database's system catalogs as tables and stops when its login cannot read them (found profiling the N-CEN silver tables: a refusal on a system view, and an error line that printed the address).

## Done when

- A database input is read through the platform's SQLAlchemy layer, so every supported store is profiled by the same path, and only the schemas the caller names are listed (never a system catalog).
- It is proved on PostgreSQL and MySQL stores with the same invented tables and the same findings.
- An error line never prints an address or a login.
- `skills/data-profiling/SKILL.md` names no database for this input and drops the workaround of exporting tables to files.

## Parts

- [x] Write the failing test: a database input on each supported store gives the same findings, and a login that cannot read system catalogs still profiles (tests/contracts/test_profiler_database_input.py, tests/storage_adapters/test_profiler_database_input.py; failed on the old attach: unable to open the database) (2026-12-16 11:32 ET)
- [x] Read tables through the platform's database layer, in the schemas the caller names (`env:VARIABLE#schema[.table]`, SQLAlchemy, a CSV working copy; the engine is disposed so no session stays open) (2026-12-16 11:32 ET)
- [x] Mask addresses and logins in every error line, with a test (test_an_error_line_never_prints_the_address) (2026-12-16 11:32 ET)
- [x] Prove it on PostgreSQL and on a MySQL store with the same invented tables (adapter_test.sh: both engines pass); the hosted silver tables are profiled next (2026-12-16 11:32 ET)
- [x] Learning → skill: data-profiling SKILL.md, "Run this phase" (a database input names its schemas and tables; the export workaround is gone) (2026-12-16 11:32 ET)

## Answer

The profiler reads any supported database: proved on PostgreSQL and on a MySQL store with the same invented tables (`adapter_test.sh`, both pass). `data-profiling` `SKILL.md`, "Run this phase", states it.
