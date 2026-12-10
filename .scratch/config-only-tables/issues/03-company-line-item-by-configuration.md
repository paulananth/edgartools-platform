# company_line_item and company_line_item_input are built from their specs and line-items.yaml

Type: task
Status: open
Blocked by: 01, 02, 10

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

## Parts

- [ ] The grammar gains what this build needs and lacks (found by ticket 01's review): `like` (`unit LIKE '%/shares'`), the days between two dates (an annual period is 364 to 371 days), the month of a date (the fiscal year), a union step; the JSON trace and the flag arrays become the input table's own rows and columns; each operation evaluated by the engine (ticket 10) and added to its every-operation test
- [ ] Parity on the disposable store: both tables equal today's rows (count, keys and every value), answers written once
- [ ] The existing line-item and split-adjustment tests pass against the configured build
- [ ] A changed list in `line-items.yaml` changes the chosen concept, shown by a test
- [ ] The RDM crosswalk test (`line-items.yaml` equals `financial-line-items`) still holds
- [ ] Python line-item code deleted; `rules check` passes
- [ ] Learning → skill: company-financials "standard line items" names the spec as the place; or "none"
