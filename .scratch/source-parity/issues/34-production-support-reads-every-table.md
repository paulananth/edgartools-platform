# Production support reads every table

Type: task
Status: closed
Blocked by:

## Question

The hosted read-only login (`ops_reader`) holds `pg_monitor` and no table, so a failed load's stored records (the Merge Stage)
could not be read to find which record broke name matching. The operator ruled: production support must be able to read all
tables.

## Checklist

- [x] `provision_hosted_store.py` gives the reader `USAGE` on every schema, `SELECT` on every table now and on tables the owner creates later, and refuses a reader that could write (3 unit tests; 2026-12-02 16:30 ET)
- [x] Skills: data-platform CONNECTIONS.md names the reader's access; data-modeling NAMING.md holds the naming standards (2026-12-02 16:30 ET)
- [x] Applied to the hosted store (list first, then `--confirm`); read back: the reader selects the Merge Stage table (13,188,508 rows) and a delete is refused (2026-12-02 18:03 ET)
- [x] The reader sees 50 tables in the data database, 7 in control and 4 in config, and holds no write privilege (2026-12-02 18:03 ET)
- [ ] ~~A raw CUSIP column is readable by this login: say so in the access audit's expectations~~ deferred: the operator did not ask to hide it from production support; masking applies to users
- [x] The platform schema `lake_struct` (owner `postgres`, PUBLIC holds CREATE, empty) is left as it is: the administrator cannot change it, and the operator ruled "leave it and close it and do not change any platform level tables". The provisioning script changes and checks only schemas the administrator owns (2026-12-02 18:03 ET)
- [x] Learning → skill: data-platform CONNECTIONS.md (2026-12-02 18:03 ET)

## Independence

Cut a fresh branch and worktree off `origin/main`. The apply step changes access on the hosted store: it runs after the PR merges.
