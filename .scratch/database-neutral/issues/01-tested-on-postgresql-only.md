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
- [ ] ~~The `data-platform/OWNERSHIP.md` line that names three databases~~ deferred: a Codex worktree is editing the file
- [ ] ~~Remove from the Rust control-contract crate the reference-query and completion-storage functions that only MySQL
  or the test-only SQL generator called~~ deferred: no behaviour depends on them; its own change, with `cargo test`
- [ ] Snapshot identical after the change; contract, storage, integration and installed-package tests pass
- [ ] Review (Standards, Spec, GoF) with `risky-reviewer`
- [ ] Learning → skill
