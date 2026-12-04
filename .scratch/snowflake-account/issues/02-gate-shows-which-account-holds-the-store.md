# The readiness gate shows which account holds the store

Type: task
Status: resolved

A load was started with a passing gate while the worker file and the deployed logins secret still named the former account's
instance. The gate proves a store is ready, not which account holds it. The check is code: ask before coding.

## Parts

- [x] A gate check `ACCOUNT` that fails when the worker file's store is not an instance of the account the mirror operator signs in to (operator: "yes fix the script and skills"); `tests/unit/test_readiness.py` (2026-12-04 10:50 ET)
- [x] The loader image runs the gate as a load's first state, so the check reads the deployed secret's files there (the same script and test) (2026-12-04 10:50 ET)
- [x] Learning → skill: HOSTED-LOADS (the gate), HOSTED-LOAD-ONETIME, aws-snowflake-operations "A new, empty Snowflake account" (and the mirrorable compute family), production-support (2026-12-04 10:50 ET)
