# `rules check` refuses an append table whose key can come in two capture folders

Type: task
Status: open
Blocked by:

## Question

A hosted load ran 23 minutes before an append table refused a filing listed in two capture folders with different `observed_at`. Make `rules check` (or the one-step load's dry run) name an append silver table whose source reads more than one folder and whose rows carry the run's `observed_at`, so the error comes in seconds. A code change: ask before coding.

## Checklist

- [ ] The check names the table and the column that differs; a table that omits `observed_at` from its key and compare passes
- [ ] Learning → skill: INSTALL-SOURCE step 4's upsert line shortens
