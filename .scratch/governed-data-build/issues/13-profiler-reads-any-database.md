# The profiler reads any supported database

Type: task
Status: open
Blocked by: none

## What to build

`skills/data-profiling/scripts/profiling/inputs.py` attaches a database input through DuckDB as PostgreSQL (an address starting `postgres://` or `postgresql://`) or SQLite, and reads nothing else. The platform is database neutral: MySQL and SQL Server stores cannot be profiled, and the PostgreSQL attach lists the database's system catalogs as tables and stops when its login cannot read them (found profiling the N-CEN silver tables: a refusal on a system view, and an error line that printed the address).

## Done when

- A database input is read through the platform's SQLAlchemy layer, so every supported store is profiled by the same path, and only the schemas the caller names are listed (never a system catalog).
- It is proved on PostgreSQL and MySQL stores with the same invented tables and the same findings.
- An error line never prints an address or a login.
- `skills/data-profiling/SKILL.md` names no database for this input and drops the workaround of exporting tables to files.

## Parts

- [ ] Write the failing test: a database input on each supported store gives the same findings, and a login that cannot read system catalogs still profiles
- [ ] Read tables through the platform's database layer, in the schemas the caller names
- [ ] Mask addresses and logins in every error line, with a test
- [ ] Prove it on the N-CEN silver tables on PostgreSQL and on a MySQL store
- [ ] Learning → skill: name the skill line this changes, or write "none"
