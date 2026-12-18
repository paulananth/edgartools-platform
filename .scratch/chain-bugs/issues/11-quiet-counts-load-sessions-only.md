# The QUIET check counts load sessions only

Status: resolved
Type: bug
Owner: claude (operator, 2026-12-18: "fix it always fix root causes")

## Problem and root cause

A replay of `company-facts-part-1` failed readiness on QUIET (`loads_running` 0, `loader_sessions` 1). `readiness.py` counted every
session of the loader login, and a status read made with `worker.env` (the loader login) was open beside it. A load tags each of its
sessions `chain-<subpipeline>` (`load_jobs.application_name`), so the store already says whose a session is; the check did not read it.

## Checklist

- [x] `loader_sessions` counts only the loader login's sessions tagged as a load's; `test_a_status_read_with_the_loader_login_is_not_a_load_session` (Postgres) failed before (the function was absent, and the old count of every session of the login gave 1 for the status read alone, not 0) and passes after (2026-12-18 06:32 ET)
- [x] `HOSTED-LOADS.md` and the check's title say a load session (2026-12-18 06:32 ET)
- [x] Learning → skill: data-operations `HOSTED-LOADS.md`, the readiness line (2026-12-18 06:32 ET)
