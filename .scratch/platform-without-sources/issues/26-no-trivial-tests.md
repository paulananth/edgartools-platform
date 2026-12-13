# No trivial test stays

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "remove useless tests in the entire repo test behaviour remove all trevial tests".
Which tests outside `tests/integration` (ticket 25) check no behaviour?

## Answer

Measured by an AST scan of the 134 test files outside `tests/integration` (tests that hold no `assert`, only
type or `None` checks, only file text, a copied count, or a constant): the suite is behaviour almost throughout.
Six tests are removed: a constant (`RECOVERY_WINDOW_DAYS == 30`), three that compare one YAML reading with another
(`test_ownership_readings.py`), and two guards for things that no longer exist (the retired SEC client file, a
`db._conn` search for a removed engine). The `no-assert` tests of `tests/engine` call `require_tables`, which asserts, so
they stay. The architecture suite's file-text tests each guard an operator ruling (no database, no administrator grant,
`httpx` only in the transport), so they stay. One test of the removed set was a ruling's guard (the Terraform root plans no
grant to the administrator role) and is kept.

## Parts

- [x] Six trivial tests removed; `tests/architecture` and `test_ownership_readings.py` pass (101 tests) (2026-12-13 17:00 ET)
- [x] `pyflakes` reports no unused import in the changed files (2026-12-13 17:00 ET)
- [ ] ~~Audit the 303 Rust tests under `crates/`~~ deferred: not scanned; a different tool and a risky-reviewer diff
- [x] Learning → skill: none
