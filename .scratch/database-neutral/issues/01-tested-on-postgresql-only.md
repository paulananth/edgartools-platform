# Database neutral, tested on PostgreSQL only

Status: in progress
Operator: "how ca we still be database neutral but not forced to test mysql and postgress simplify"; on the MySQL
code: "Delete it". The plan was approved with SQL Server code going too.

The rule: rules, specs, workers and the engine name no database; database-specific code lives only in the store
modules, through SQLAlchemy; tests run on PostgreSQL; another database arrives with its module and its tests together.

## Checklist

- [x] Snapshot of every PostgreSQL install stamp and table definition, before any change (128 entries) (2026-12-23 17:27 ET)
- [x] GoF consult before the code changes: deletion only, one database left per store, so no pattern added; the
  `Store` and `Postgres` classes are left as they are (2026-12-23 17:27 ET)
- [x] MySQL and SQL Server scripts, modules and branches deleted; one refusal in `control_contract.py` (contracts pass) (2026-12-23 17:27 ET)
- [x] Their tests, CI matrices, `adapter_test.sh` default and client packages removed (CI shape test passes) (2026-12-23 17:27 ET)
- [x] One architecture test holds the neutral places free of database-specific syntax; it failed on a real
  PostgreSQL-only query in `workers/silver_land.py`, now written with SQLAlchemy, and on a planted line (2026-12-23 17:27 ET)
- [x] `CLAUDE.md`, skills and hosted-mirroring ticket 19 say the new rule (19 closed as wontfix) (2026-12-23 17:27 ET)
- [ ] ~~The `data-platform/OWNERSHIP.md` line that names three databases~~ deferred to 02: a Codex worktree is editing
  the file
- [x] Rust reference-query and completion-storage functions with no caller removed (`cargo test`, 18 passed) (2026-12-23 17:37 ET)
- [x] Snapshot identical after the change; contract, storage, integration and installed-package tests pass (128
  entries; CI runs them all again on the PR) (2026-12-23 17:37 ET)
- [x] Review (Standards, Spec, GoF) with `risky-reviewer`: a crash in `held_back`'s whole-body fallback and an error
  pattern that could report a parameter or an address, each fixed with a test that failed first; leftover wording and
  test branches removed (2026-12-23 17:37 ET)
- [x] Learning → skill: `testing`, `sql-writer`, `data-platform`, `mdm-engineering`, `bookkeeping` and `change-journal`
  name PostgreSQL alone; the rule is in `CLAUDE.md` (2026-12-23 17:37 ET)
