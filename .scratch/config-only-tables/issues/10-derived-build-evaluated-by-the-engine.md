# A derived table's build is evaluated by the Rust engine; Python reads, feeds and lands

Type: task
Status: resolved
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
  - Equality joins are hash-based; a correlated subquery scans its one partition.
  - `on: true` is allowed only against a values table.
  - A recursive step has an iteration cap.

## Parts

- [x] Rust `derivation/` (exact decimal `value.rs`, check and evaluator `mod.rs`), `Derivation` and `check_build` in `python.rs`, `DerivationEngine` in `rules/source_engine.py`; `tests/derivation.rs` holds every grammar operation with written answers (nulls, ties, decimals, overflow, division, recursion, the partition refusals), 12 tests; the crate's 37 test binaries pass under `--locked` (2026-12-09 21:19 ET)
- [x] Exact decimal chosen: `dashu-float` (arbitrary precision, `ln` and `exp`; `bigdecimal` 0.4 has `exp` but no `ln`). The growth rate `exp(ln(end/start)/years) - 1` at 60 digits equals PostgreSQL numeric's `round(exp(ln(round(end,40)/start)/years)-1, 10)` on 2,000 invented cases (0 differ) and Python's correctly rounded decimal on 2,003 (0 differ) (2026-12-09 20:38 ET)
- [x] `Cargo.lock` under `--locked` with `dashu-int` and `dashu-float`; the wheel builds and imports (`uv sync --extra engine`) (2026-12-09 21:19 ET)
- [x] The loader image builds with the engine and imports `Derivation`: `loader-image.yml`'s step "Smoke the derived-table engine" checks every silver build in the image with the engine and evaluates each through `Derivation`; in #2545's image it printed `derived builds checked and evaluated: silver:company_split`, and on rules whose build names a missing partition column the same script fails with the engine's refusal (2026-12-10 06:00 ET)
- [x] Parity on disposable PostgreSQL and MySQL stores: the SQLAlchemy compiler's statement and the engine gave equal rows, compared at the column's 4 places, for all 32 operations and 5 aggregates (37 of 37 on each store) and for `company_split` (6 rows on each); no MySQL difference. Run once on the adapter test stores, never committed, since it compares with the compiler this PR deletes; the answers are written by hand into `tests/silver_storage/test_derived_build.py` (`OPERATION_ANSWERS`, `AGGREGATE_ANSWERS`), 54 tests on each store, and three answers changed by one digit each failed (`ln`, `window lag`, `count`) (2026-12-09 22:11 ET)
- [x] `derived.run` reads each declared table for a batch of partitions (only the columns the build names), the engine evaluates, the writer lands; `company_split` declares `partition: company_key`; the split and derived-build storage tests pass on PostgreSQL and MySQL (16 each), the split, line-item and derive-worker integration tests on PostgreSQL (77) (2026-12-09 21:19 ET)
- [x] Hosted, read-only: the engine's `company_split` equals the compiled SQL's, 147 rows, same digest, from 6,025,291 facts of 395 companies (2026-12-09 21:19 ET)
- [x] Register the spec with its partition (deployer login), rebuild `company_split` on the hosted store, read back from Gold (operator, 2026-12-10: "go ahead with the hosted rebuild", then "Do both" for the mirror and Gold). Verified on the hosted stores from this Mac, from main at #2545:
  - `deploy-silver.sh` with the deployer's file recorded the spec over the held one (same shape; its digest changed and the build holds `partition: company_key`); the other 95 were unchanged.
  - `derived.run` with the loader login landed 147 rows of 96 companies into the empty table in 1 min 51 s (147 inserted).
  - The mirror lacked `silver.company_split` though `sources/managed-mirror.yaml` lists it: `ALTER_MIRROR` added it, and it read `REPLICATING` five minutes later (99 tables).
  - The Gold build (`snowflake_deploy.py gold`) made all 116 views, `fact_company_split` among them; Gold's rows equal silver's: 147 rows, 96 companies, one digest over every column.
  - The Gold build's link tests fail for `company_fact` and `company_split`: 37 of `company_fact`'s 395 companies (239,299 rows; 5 of `company_split`'s 96, 7 rows) have no Company master in MDM. That gap is in the company facts load, not in this build.
  (2026-12-10 06:38 ET)
- [x] The SQLAlchemy compiler (`statement`, `_add_days_construct`) and its compile-only tests are deleted; each store keeps its read and land round trip in the storage tests; integration (split, line items, derive worker) 32 on PostgreSQL and 32 on MySQL (2026-12-09 22:11 ET)
- [x] The check is the engine's: `derived.check(spec, reads)` calls `check_build` with the registered spec of each read, at registration (`database.register`, both stores) and in `rules check` (`silver:<table>`, against the spec files of the tables a build reads); the Python grammar check is deleted. Each of the 24 refusal cases the Python check's tests held is refused by the engine (unit, 75 tests), and a spec file that does not load is reported refused; a column a read does not hold is now refused when the spec is checked, not when it runs; a value cell's refusal names the expected form, not the engine's type (2026-12-09 22:11 ET)
- [x] Measured on the hosted store from this Mac (6,025,291 facts, 395 companies, the largest 50,836): the compiled SQL 1.6 s inside the store; the engine 112 s, of which evaluating 26 s (slowest company 0.5 s), JSON 14 s, the rest reading the rows over the network (reading the 8 named columns alone takes 39 s, all 15 take 53 s). First run 246 s, before the engine named its columns and Python sent cells by column type (2026-12-09 21:19 ET)
- [ ] ~~A byte cap per partition~~ deferred to no ticket: the operator's rule removes size bounds (2026-12-01); the largest partition is 50,836 facts
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered:
  - SQL's answers where the engine differed:
    - a sum of whole numbers is an exact decimal;
    - `in` over no rows is false;
    - a date joins the timestamp of its midnight;
    - a cast over `DECIMAL(p,s)` is refused;
    - `round` pads;
    - a timestamp's text uses a space;
    - an empty `lag` offset is empty;
    - an order over two kinds is refused;
    - `add_days` out of range is refused.
  - Refusals:
    - a column outside the groups;
    - `having` with no grouping;
    - an aggregate or window inside a one-expression operation;
    - a left join from values onto a partitioned source;
    - `on: true` onto a partitioned source;
    - a recursive step whose `start` reads no partitioned source.
  - `ln` and `exp` as operations.
  - Rows with no partition value land as one partition.
  - Decimal places are `i64`.
  - Cells are sent by logical type.
  - The 5 new tests each failed on the reviewed commit with the wrong answer: `[]` for the date join, `2.0000000000` for 10 / 4, and 0 for `not in` over no rows; the refusal test (the left join was accepted); and `[(1, 'a')]` with no empty-partition rows.
  - Results: crate 259 tests; storage 17 on PostgreSQL and 17 on MySQL; integration 32 and 32 (2026-12-09 21:43 ET)
- [x] Type inference in the check: `case`, `coalesce`, `lag` and `min` give the type of the branch taken. In SQL, `coalesce(decimal, 1) / 3` divides as a decimal, but here it divides as whole numbers when the 1 is taken. Done: the check gives each expression its kind, a choice's whole-number branches beside a decimal give a decimal, and a recursive step's columns have `start`'s types, as in PostgreSQL: `then` giving a decimal where `start` gives a whole number is refused, and `then`'s whole number under `start`'s decimal is a decimal (the reviews found this direction; its check failed first with `0.0000` for 2 / 3). `a_choice_between_a_decimal_and_a_whole_number_is_a_decimal` failed first with `0.0000000000` for `coalesce(amount, 1) / 3`, where SQL gives `0.3333333333`; crate 260 tests under `--locked`; derived unit 75; storage 54 and 54; integration 32 and 32; data-onboarding `TARGETS.md` states the rule (2026-12-10 06:59 ET)
- [ ] ~~Hash-based correlated subqueries: `exists` and `in` run their subquery once per outer row.~~ dropped (operator, 2026-12-10: "this will be a big waste", then "go ahead"): no build uses `exists` or `in`, and the partition rule keeps each subquery to one company's rows; the ticket whose build measures slow adds it
- [x] Known differences, kept by design and listed in the parity part (data-onboarding `TARGETS.md` lists the three, #2543) (2026-12-10 06:59 ET):
  - text orders by code point, not by a database collation;
  - a quotient keeps 40 places where PostgreSQL keeps about 16 significant digits, compared at the column's scale;
  - an instant's text is RFC 3339.
- [x] Learning → skill: data-onboarding `TARGETS.md` says a build declares `partition` and is evaluated by the engine one partition at a time, what the check refuses, that it answers as PostgreSQL numeric does on every store with the three kept differences, and where an operation's written-answer test goes; testing says `cargo test` runs from `crates/source-contract` (#2543) (2026-12-09 22:21 ET)
