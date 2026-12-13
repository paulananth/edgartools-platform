# Integration tests assert behaviour, not file contents

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "remove unused and trival integration tests, test only behaviour not getter and setter".
Which of the 10,600 lines of `tests/integration` check no behaviour, and what in them is unused?

## Answer

Measured by listing every test of 118 that is under 8 lines or holds no `assert`, and reading each suspect:
the suite is behaviour almost throughout (refusals, repeated passes, joins, reviews). Four tests compare two YAML files
with each other and no code runs (`test_the_reading_columns_are_the_specs` in the custody and ownership silver tests,
`test_the_rows_fit_the_silver_spec` in the company-fact and N-PORT holding tests): the writer's own landing tests in the
same files fail when a column is missing, so they are removed. Two code-set tests assert a copied row count
(246, 11); the row-for-row comparison stays and the count goes. Unused imports (13) and one unused variable are removed.
Two `saved = frozen.of(...)` lines stay: the call validates the document and raises on a bad one.

## Parts

- [x] Four two-file comparison tests removed; the files' landing tests still cover a column the writer does not take (2026-12-13 16:53 ET)
- [x] Copied counts removed from the two code-set tests; both pass on a local store (2026-12-13 16:53 ET)
- [x] Unused imports and the unused `baseline` and `ids` variables removed; `pyflakes` reports none of them; the 17 changed test files collect (189 tests) (2026-12-13 16:53 ET)
- [ ] ~~Remove `saved = frozen.of(...)` in two bookkeeping tests~~ deferred: the call is the document check
- [x] Learning → skill: none
