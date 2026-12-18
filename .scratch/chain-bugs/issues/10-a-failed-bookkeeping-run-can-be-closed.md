# A Bookkeeping run that cannot or need not finish can be closed

Status: resolved
Type: bug
Owner: claude (operator, 2026-12-18: "fix the skill you should be able to close a failed bookkeeping run")

## Problem and root cause

A run left `running` by a stopped load (`7b32af42`, `daily-20170310`, created 18:17 ET 2026-12-17, stopped at 18:20 ET) had no lease, item,
delivery or log line, and a later run covered its delivery. The skill said an abandoned run exists, and the engine had `abandon`, but
no command reached it: only a load that met a refusal could set it. The operator's only way to close the run was a replay of its part,
which failed at the readiness check and so closed nothing.

## Checklist

- [x] `bezalel bookkeeping abandon <run-id> --message` closes a run; `test_init_adds_the_abandoned_state_to_a_populated_store_that_holds_the_schema_alone` (`tests/integration/test_bookkeeping_read_upgrade_postgres.py`, its abandon assertion, which now goes through the command) failed before (`run_command` had no `abandon`, so it ran finalize and raised on the missing `limit`) and passes after (2026-12-18 06:27 ET)
- [x] The control-only guard builds the command with domains blocked (`tests/architecture/test_bookkeeping_control_only.py`) (2026-12-18 06:27 ET)
- [x] The bookkeeping skill says when to close a run and when not to (2026-12-18 06:27 ET)
- [x] Run `7b32af42` closed with the command: state `abandoned`, message kept in its checks (2026-12-18 06:27 ET)
- [x] The replay of `company-facts-part-1` failed in `readiness.py` on QUIET (`loads_running` 0, `loader_sessions` 1): the check counts every session of the loader login, and a loop of `bookkeeping status` reads I ran with `worker.env` (the loader login) was still open beside it; a read of the loader's sessions after the loop ended found none (2026-12-18 06:29 ET). Inferred from timing, the loop's session was not read while open. A check that counts any loader session cannot tell a load from a read made with the same login
- [x] Learning → skill: bookkeeping `SKILL.md`, the abandoned-run paragraph (2026-12-18 06:27 ET)
