# Production support reads every table

Type: task
Status: open
Blocked by:

## Question

The hosted read-only login (`ops_reader`) holds `pg_monitor` and no table, so a failed load's stored records (the Merge Stage)
could not be read to find which record broke name matching. The operator ruled: production support must be able to read all
tables.

## Checklist

- [x] `provision_hosted_store.py` gives the reader `USAGE` on every schema, `SELECT` on every table now and on tables the owner creates later, and refuses a reader that could write (3 unit tests; 2026-12-02 16:30 ET)
- [x] Skills: data-platform CONNECTIONS.md names the reader's access; data-modeling NAMING.md holds the naming standards (2026-12-02 16:30 ET)
- [ ] Apply to the hosted store: list first (no `--confirm`), then `--confirm`; read back that the reader selects a Merge Stage table and cannot write one
- [ ] Count the tables the reader sees in each store (counts only, never a value)
- [ ] A raw CUSIP column is readable by this login: users never see it (masking rule); say so in the access audit's expectations
- [ ] Learning → skill: data-platform CONNECTIONS.md (done with the first commit)

## Independence

Cut a fresh branch and worktree off `origin/main`. The apply step changes access on the hosted store: it runs after the PR merges.
