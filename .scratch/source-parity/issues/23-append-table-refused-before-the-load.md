# `rules check` refuses an append table whose key can come in two capture folders

Type: task
Status: resolved
Blocked by:

## Question

A hosted load ran 23 minutes before an append table refused a filing listed in two capture folders with different `observed_at`. Make `rules check` (or the one-step load's dry run) name an append silver table whose source reads more than one folder and whose rows carry the run's `observed_at`, so the error comes in seconds. A code change: ask before coding.

## Checklist

- [ ] ~~The check names the table and the column that differs~~ deferred to 28-remaining-append-tables-to-upsert: append is retired and every append spec moves to `upsert`, which refuses no changed row, so no table can fail this way
- [x] Learning → skill: none; TARGETS.md already says `load_mode` is `upsert` (2026-12-02 22:20 ET)
