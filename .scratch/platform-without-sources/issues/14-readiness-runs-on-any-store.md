# Readiness runs on any store, and names the one it reads

Type: task
Status: open
Blocked by: none

## Question

`skills/data-operations/scripts/readiness.py` reads the hosted stores folder when `--stores` is not given, and its checks
assume the hosted deployment. On a disposable PostgreSQL store with no source it failed:

- ACCOUNT and MIRRORED sign in to Snowflake and read the hosted mirror, and `reader.env` must exist: a store with no
  Snowflake mirror cannot pass.
- GUARDS, REFERENCE and REGISTERED gave no evidence: "loader facts unreadable: TypeError".
- LOGINS: `governance.env` did "not answer (OperationalError)", though the same login ran `rules deploy` and
  `rules register`.
- QUIET counted one loader session (possibly the check's own).

Can readiness pass on a store with no Snowflake mirror, and should it refuse to run without an explicit stores folder?
A run with no `--stores` reads, and on a full pass reopens, the hosted gate.

## Parts

- [ ] Each failure's root cause (the TypeError, the governance login, the session count)
- [ ] The hosted-only checks named as such, or made to pass on a store without a mirror; no default stores folder
- [ ] Learning → skill
