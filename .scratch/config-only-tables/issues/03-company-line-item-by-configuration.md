# company_line_item and company_line_item_input are built from their specs and line-items.yaml

Type: task
Status: resolved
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
- [x] line-items.yaml's refusals (unknown line items, positions 1, 2, ..., a flag with no match type, `as_of: report` on a duration, a term naming a line item that names another) are checked when the rules are, before the Python line-item code goes. A build declares `refusals` (`{refuse, query}`): the engine evaluates each once, over the values and the steps that read only them, when the build is checked (registration and `rules check`), and refuses with its words and the first row; a query that reads a partitioned table is refused. A rules-file row naming a column its value does not declare is refused when the spec file is read, so a misspelled key never reaches the build as an empty value; a wrong type was already refused by the engine. Tests failed first: the engine's two (`refusals` an unknown key), the key refusal (`DID NOT RAISE`) and the five map refusals and the misspelled key on a copy of the real file (6 failed, `rules check` ok on each). Crate all ok, unit 3394, line items and splits on both stores 18 and 18, `rules check` 28 ok; data-onboarding `TARGETS.md` and company-financials name `refusals` (2026-12-10 19:09 ET)
- [x] Review findings (risky-reviewer: Standards, Spec, GoF): a row with no line item, no position, or a taxonomy other than us-gaap or ifrs-full is refused, as `parse` refuses it (failed first: the build checked `ok` for each of three such rows); an entry's position clashing with a computed entry's, and the misspelled key named in its refusal, each have a test; the refusals' comments say they run whenever the build is made, before a run too. GoF's extraction of `Derivation::new`'s per-key checks is its own change, not this ticket's. Map tests 12, line items on both stores 51 and 51, splits 6 and 6, `rules check` 28 ok (2026-12-10 19:14 ET)
- [ ] ~~The code set's periods (the map names exactly `financial-line-items`' codes, each with its period)~~ deferred to 04: it compares with the pinned RDM code set, and reading a code set as `values` is ticket 04's operation
- [x] The switch: the source's line-item steps name no Python build, so its units build the declared tables; `rebuild`
  builds `company_line_item` with `company_line_item_input` from one evaluation (`together`, the taking table skipped and
  then checked); the Python builds, the `silver line-items` command and the SQL (`query`, `_steps`, `straight`, `build`,
  the split SQL) are gone. Tests: the worker's units drive the declared tables; the rebuild evaluates the line items once
  and never the input alone (failed first: `assert 0 == 1`, the line items' declared build never evaluated); line items
  and splits 21, the worker 19, unit 729; `rules check` ok. The source file's change is a new processing identity: the
  next company-facts load processes its files again (review) (2026-12-10 17:28 ET)
- [ ] ~~Python line-item code deleted~~ deferred to 04: the SQL is gone; the map's reader (`parse`, `load`, `published`, `words`, `NO_CONCEPT`) stays while `measures.py` reads it. Before it goes, ticket 04 writes as `refusals` the checks only it makes: the code set's periods; a term's numbering (terms 1, 2, ..., choices 1, 2, ...), optional on every choice or none, one line item or concepts per term, a required first term, a fact read by each computed entry, and a term only on a computed entry; a computed entry is a sum or a difference; a flag or a kind, not both; `as_of` period or report; a concept's name and taxonomy; a flag's match broad, narrow or close; each name once; `split_places` 0 to 30
- [x] Learning → skill: company-financials "The map is rules configuration, and so is the build" names the spec as the place, the engine as its evaluator and a changed map as a rebuild of every company (2026-12-10 17:28 ET)