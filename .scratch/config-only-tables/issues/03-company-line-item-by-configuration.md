# company_line_item and company_line_item_input are built from their specs and line-items.yaml

Type: task
Status: claimed
Blocked by: 01, 02, 10, 11

## Question

Move `line_items._steps`, the latest-copy rule, the fiscal-year rule and the split adjustment into configuration.

## Design to implement

- Written in ticket 01's structured form, never SQL text (the platform is database neutral): `DISTINCT ON` becomes a
  `row_number` window, the trace's JSON list becomes the input table's own query.
- `silver-company-line-item.yaml` and `silver-company-line-item-input.yaml` carry `build.steps`: the direct, term and
  computed entries (joined from `values` tables rendered from `line-items.yaml` lists, as `_steps` renders them now),
  the latest-copy order (`filed DESC, accession_number DESC, uses DESC, unit`), fiscal year of the period end
  (January to May belongs to the previous year), `split_ranked`, `split_cumulative` and the `_adjusted` step
  (share counts times, per-share figures divided by, the cumulative ratio; rounded to `split_places`).
- `line-items.yaml` keeps its meaning; the parts the Python parses (`Entry`, `Term`) become the `values` tables the
  spec names. `split_places` (10) and the flag matches (`FLAG_MATCH`) move to the file.
- Both tables come from one query as today: one step list, two final selects.
- Delete `line_items.py` (`query`, `statements`, `_steps`, `build`, `straight`, `parse`) once proven.

## Decisions

- **`line-items.yaml` is flat tables** (operator, 2026-12-10: "Flat tables in the file"): one list of entries (line item,
  taxonomy, position, concept, flag or kind, as_of), one of computed entries and one of terms, read by the build as
  they are (`from: {file, at}`); no Python between the file and the engine. The RDM crosswalk test reads the entry rows.
- **The two tables share one step list** (operator, 2026-12-10: "Share the steps"): `company_line_item`'s spec holds
  the steps; `company_line_item_input`'s spec names them (`steps_of: company_line_item`) and holds only its select.
  Shared in the configuration (operator, 2026-12-10: "Share in configuration"): reading the spec file copies the named
  spec's steps in, as `from: {file, at}` reads values; registration and `rules check` verify the named spec exists and
  reads the same tables. The steps run once for both tables, and each load rebuilds only the companies it changed
  (ticket 11).
- **The grammar** (follows from the ticket's list and the code it replaces): `like`, the days between two dates, the
  month of a date and a `union` step are added; `DISTINCT ON` is a `row_number` window step; `array_agg(...)[1]` is a
  ranked step joined on its first rank; `bool_and` is a count of missing terms equal to 0; the flag arrays and the
  JSON trace are the tables' own columns and rows.

## Parts

- [x] The grammar gains what this build needs: `like`, `concat` (the cross-taxonomy name), `days_between` (an annual period is 364 to 371 days), `month` and `year` (the fiscal year) and a `union` step, each evaluated by the engine with its answer written in `crates/source-contract/tests/derivation.rs` and landed on each store by the every-operation test. Both new Rust tests failed first (the engine refused the unknown operations and step); two changed storage answers failed (`concat`, `days_between`). Crate 262; derived unit 80; storage 53 and 53 (2026-12-10 07:34 ET)
- [x] Both specs declare their build: `company_line_item`'s 37 steps over `company_fact` and `company_split`, reading line-items.yaml's tables through `from: {file, at}`, and `company_line_item_input` taking them (`steps_of`) with its own select. The rules language has no loop, so the line items are chosen in two passes; `line_items.parse` refuses a term naming a line item that names another (the unit test failed first: no refusal). The worker still runs the SQL (the units name their Python build). The engine's check and `rules check` ok; the line-item and split fixtures pass on the configured build (2026-12-10 10:26 ET)
- [x] The flag arrays and the JSON trace become the tables' own columns and the input table's rows: `computed`, `basis`, `industry_kind` and `revenue_quality_check` are columns of the build, and the input select gives one row per term or cover-page copy: the fixtures' basis, computed-inputs and cover-page tests pass on the configured build, and the local store's rows equal the SQL's (2026-12-10 10:26 ET)
- [x] A spec takes another spec's steps (`steps_of`), copied in when the spec file is read (its reads, partition, values, lookups and steps; its own select); a named table with no spec file beside it, with no build, or itself taking steps is refused, and so is a build holding more than `steps_of` and `select`. The build keeps `steps_of: {table, select}`, that table's select, which the engine checks with the rest, so only what that select reads is no leftover; two spec files beside it naming the table are refused (reviews). Tests: the 5 unit tests and the engine's failed first (no `steps_of`; the engine refused the key); crate 263, unit 172, storage 53 and 53, `rules check` all ok (2026-12-10 08:01 ET)
- [x] `line-items.yaml` rewritten as flat tables, its meaning unchanged: `entries` (105 with the computed), `computed_entries`, `terms` (each choice a row), `flags` (each flag's match type, out of Python), `periods`, `larger_total_check` and `split_places`, each row a mapping naming only its columns; `line_items.parse` reads them into the same `LineItems`. Shown once (not committed): the old parser on the nested file and the new one on the flat file give equal line items (23, 105 entries, 29 terms), an equal crosswalk and the identical SQL query; unit 63, line item integration 5 and 5 (2026-12-10 07:45 ET)
- [x] Parity: both tables equal the SQL's rows, count, keys and every value compared as numbers, on the shared local store (2 companies: 805 and 29 rows) and read only on the hosted store (116,357 and 7,760 rows); one changed answer (the tie-break and the list order) made the comparison fail (85 basis, 19 computed, 75 input rows). A one-off script, not committed (2026-12-10 10:26 ET)
- [x] Speed against the load window: at the captured size (7,730 filers) the configured build would take about 2.4 h
  against the 2-hour window (estimated from the hosted measurements). Operator, 2026-12-10: "Rebuild changed companies
  (Recommended)"; the evaluate-once and per-partition parts are ticket 11's, and the Python code is deleted after it (2026-12-10 11:04 ET)
- [x] The existing line-item and split-adjustment tests pass against the configured build: both fixtures build each table by the SQL query and by `derived.run`; line items 10 passed, splits 18 passed, the 3-for-1 rounding included (2026-12-10 10:26 ET)
- [x] A changed list in `line-items.yaml` changes the chosen concept, shown by a test: revenue's list with SalesRevenueNet put before the contract revenue chooses SalesRevenueNet's 520, not the contract revenue's 500, with no code changed (`test_a_changed_list_changes_the_chosen_concept`) (2026-12-10 17:28 ET)
- [x] The RDM crosswalk test (`line-items.yaml` equals `financial-line-items`) still holds: `line_items.parse` and `crosswalk_of` stay (the measures read them until ticket 04), and the unit tests pass (2026-12-10 17:28 ET)
- [ ] line-items.yaml's refusals (unknown line items, positions 1, 2, ..., a flag with no match type, `as_of: report` on a duration, a term naming a line item that names another, the code set's periods) are checked when the rules are, before the Python line-item code goes: a misspelled key reaches the build as an empty value
- [x] The switch: the source's line-item steps name no Python build, so its units build the declared tables; `rebuild`
  builds `company_line_item` with `company_line_item_input` from one evaluation (`together`, the taking table skipped and
  then checked); the Python builds, the `silver line-items` command and the SQL (`query`, `_steps`, `straight`, `build`,
  the split SQL) are gone. Tests: the worker's units drive the declared tables; the rebuild evaluates the line items once
  and never the input alone (failed first: `assert 0 == 1`, the line items' declared build never evaluated); line items
  and splits 21, the worker 19, unit 729; `rules check` ok. The source file's change is a new processing identity: the
  next company-facts load processes its files again (review) (2026-12-10 17:28 ET)
- [ ] Python line-item code deleted: the SQL is gone; the map's reader (`parse`, `load`, `published`, `words`, `NO_CONCEPT`) stays while `measures.py` reads it, and goes with ticket 04 once its checks are the rules check's (the part above)
- [x] Learning → skill: company-financials "The map is rules configuration, and so is the build" names the spec as the place, the engine as its evaluator and a changed map as a rebuild of every company (2026-12-10 17:28 ET)