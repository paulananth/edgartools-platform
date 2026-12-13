# Readiness runs on any store, and names the one it reads

Type: task
Status: resolved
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

## Answer

On a disposable store (`local-test-stores.py up`, no source) four causes made five checks fail:

- No `reader.env`: the store has no reader login, so `sql_facts` and `registration_facts` called `in_database(None, ...)`
  and raised `TypeError`. GUARDS, REFERENCE and REGISTERED read nothing. QUIET's "one session" was the fallback value
  returned when that read failed, not a session. A disposable store reads those facts with `owner.env`.
- `governance.env` is granted `data` and `config` only (it deploys and registers rules); the check also tried `control`
  (`permission denied for database "control"`). Each duty file now names the databases of its duty.
- ACCOUNT, MIRRORED and GUARDS (the loader's hardened role) exist only on the hosted deployment. `--disposable` does not ask them.
- With no `--stores`, the run read the hosted folder and, on a full pass, rewrote its `readiness.json`. `--stores` (or
  `STORES`) is now required.

After the fix a disposable store with no source and no deployed rules still fails REFERENCE and REGISTERED (0 codes,
0 specs, 0 policies, 0 Dataset Contracts): their rule is `> 0`, and a platform with no source has none. That is ticket 08's
question, not this one.

## Parts

- [x] Each failure's root cause (the TypeError, the governance login, the session count): found by running readiness on a
  disposable store and connecting each duty login to each database (2026-12-13 18:38 ET)
- [x] The hosted-only checks named as such (`--disposable`); no default stores folder; tests in
  `tests/contracts/test_readiness_stores.py` fail on the old code (the session count and the missing `--stores` by
  assertion; the other four on the new `hosted` argument) and `tests/contracts` passes: 43 tests (2026-12-13 18:38 ET)
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md` (the gate) and init runbook step 9 name `--stores` and
  `--disposable` (2026-12-13 18:38 ET)
