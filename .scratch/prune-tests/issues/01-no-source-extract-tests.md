# 01: No source-extract tests, no tautological database tests

Status: open

Operator, 2026-12-23: "remove all tautological tests for database only keep functional and behaviorual test
for merging remove tests for source extracts". For the database tests the operator chose "Tautological only":
delete only those that cannot fail when behaviour breaks.

One rule: a test whose assertion stops at a Source Extract (the tables of one captured file and their receipt,
with its bounds, checks and publication) goes. A test that goes on to combine, preparation, the Merge Stage,
silver or Bookkeeping, or reads an earlier step's output, stays.

Removed: 222 Python tests (217 in tests/engine, 4 in tests/integration, 1 in tests/silver_storage) and
219 Rust tests of the source engine (284 before, 65 after).

Tautological database tests removed, three: a landing test that compared two fakes' output; a migration list
compared with the folder it is read from (the literal list is asserted in test_mdm_schema_comments); two
hand-written test lists compared with each other.

- [x] Remove the source-extract tests and the sample files only they read (counts above, by `git grep`) (2026-12-23 18:16 ET)
- [x] Keep the tests that reach past the extract; move the sample data they borrow to tests/support (engine folder run) (2026-12-23 18:16 ET)
- [x] Remove the tautological database tests; integration and silver runs pass without them (2026-12-23 18:16 ET)
- [x] Contracts, architecture, integration, storage, silver and cargo tests pass locally (2026-12-23 18:16 ET)
- [x] Packaging tests pass on the commit: 347 passed (tests/engine with the installed-package files) (2026-12-23 18:24 ET)
- [x] Review: Standards, Spec, GoF (risky-reviewer); findings fixed, the source.read safety tests stay removed as source-extract tests (2026-12-23 18:24 ET)
- [ ] CI green, merged
- [x] No standing rule about writing source-extract tests (operator, 2026-12-23: "remove rule write no source-extract test") (2026-12-23 18:26 ET)
- [x] Learning → skill: none (2026-12-23 18:26 ET)
