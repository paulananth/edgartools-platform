# A derived table's build is evaluated by the Rust engine; Python reads, feeds and lands

Type: task
Status: in progress
Blocked by: 01, 02

## Question

Evaluate the `build` grammar in the Rust engine instead of compiling it to SQL through SQLAlchemy (operator,
2026-12-09: "still called by python but not using SQL by SQLAlchemy rules using the same way as extract and merge").

## Design to implement

- **Partitioned streaming.**
  - A build declares `partition` (the key every step keeps apart, `company_key` for the five tables). The Rust check
    refuses a step that crosses partitions: a join between partitioned sources equates the key, a window partitions
    by it, a `group_by` holds it, and an `exists` or `in` correlates on it.
  - Python reads each declared table for a batch of keys through the store's own table reader (a plain read by key,
    with no SQL from the rules). It pushes each partition's rows into a Rust `Derivation` and lands what it returns
    through `writer.land`.
  - The steps that read only `values` or `lookups` are evaluated once.
- **One definition, with PostgreSQL numeric as the reference.**
  - Integers are `i64`, and overflow is an error.
  - Decimals are exact, with arbitrary precision. `ln` and `exp` are computed to guard digits, and results are compared
    at the column's declared scale.
  - Values cross the boundary as text, never as floats.
  - Nulls follow SQL three-valued logic.
  - Nulls sort last when ascending, and text compares by code point.
  - Ties in windows break on the read's declared key, and output is sorted by the table key.
- **Checking.** `derived.check` moves into Rust (`check_build`) and is called on registration and by `rules check`. It is
  stricter than today: it also checks that columns exist, infers types and applies the partition rule. `resolve`
  (`from: {file, at}`) stays in Python, which reads the files.
- **Limits.**
  - Equality joins and correlated subqueries are hash-based.
  - `on: true` is allowed only against a values table.
  - A recursive step has an iteration cap.

## Parts

- [x] Rust `derivation/` (exact decimal `value.rs`, check and evaluator `mod.rs`), `Derivation` and `check_build` in `python.rs`, `DerivationEngine` in `rules/source_engine.py`; `tests/derivation.rs` holds every grammar operation with written answers (nulls, ties, decimals, overflow, division, recursion, the partition refusals), 12 tests; the crate's 37 test binaries pass under `--locked` (2026-12-09 21:19 ET)
- [x] Exact decimal chosen: `dashu-float` (arbitrary precision, `ln` and `exp`; `bigdecimal` 0.4 has `exp` but no `ln`). The growth rate `exp(ln(end/start)/years) - 1` at 60 digits equals PostgreSQL numeric's `round(exp(ln(round(end,40)/start)/years)-1, 10)` on 2,000 invented cases (0 differ) and Python's correctly rounded decimal on 2,003 (0 differ) (2026-12-09 20:38 ET)
- [x] `Cargo.lock` under `--locked` with `dashu-int` and `dashu-float`; the wheel builds and imports (`uv sync --extra engine`) (2026-12-09 21:19 ET)
- [ ] The loader image builds with the engine and imports `Derivation`
- [ ] Parity on disposable PostgreSQL and MySQL stores: the SQLAlchemy path and the engine give equal rows for every operation and for `company_split`; a known MySQL difference listed, never hidden
- [x] `derived.run` reads each declared table for a batch of partitions (only the columns the build names), the engine evaluates, the writer lands; `company_split` declares `partition: company_key`; the split and derived-build storage tests pass on PostgreSQL and MySQL (16 each), the split, line-item and derive-worker integration tests on PostgreSQL (77) (2026-12-09 21:19 ET)
- [x] Hosted, read-only: the engine's `company_split` equals the compiled SQL's, 147 rows, same digest, from 6,025,291 facts of 395 companies (2026-12-09 21:19 ET)
- [ ] Register the spec with its partition (deployer login), rebuild `company_split` on the hosted store, read back from Gold
- [ ] The SQLAlchemy compiler and its compile-only tests are deleted; one read and land round trip per store stays
- [x] Measured on the hosted store from this Mac (6,025,291 facts, 395 companies, the largest 50,836): the compiled SQL 1.6 s inside the store; the engine 112 s, of which evaluating 26 s (slowest company 0.5 s), JSON 14 s, the rest reading the rows over the network (reading the 8 named columns alone takes 39 s, all 15 take 53 s). First run 246 s, before the engine named its columns and Python sent cells by column type (2026-12-09 21:19 ET)
- [ ] ~~A byte cap per partition~~ deferred to no ticket: the operator's rule removes size bounds (2026-12-01); the largest partition is 50,836 facts
- [ ] Learning → skill
