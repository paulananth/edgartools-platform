# company_split is built from its spec and a rules file

Type: task
Status: open
Blocked by: 01

## Question

Move `line_items.split_steps` and its constants into configuration.

## Design to implement

- `sources/sec.company-facts/silver-company-split.yaml` gets `build.steps`: `split_ratio`, `restated`, `split_candidate`,
  `split_tagged`, `split`, written in ticket 01's structured form (no SQL text: the platform is database neutral), with
  `split_ranked` and `split_cumulative` kept for the line items' adjustment and declared in ticket 03.
- `sources/sec.company-facts/splits.yaml` holds the values: the ratio list (`SPLIT_RATIOS`), `tolerance` (0.02), the least
  restated share counts (`SPLIT_FACTS`, 3), the tag names (`SPLIT_TAGS`) and the tag window in days (`SPLIT_TAG_DAYS`, 400).
  The reverse ratios are written out or derived by one declared rule, never a copy.
- Delete `SPLIT_*`, `split_steps`, `split_query` and `build_splits` once proven.

## Parts

- [ ] The grammar gains what this build needs and lacks (found by ticket 01's review): a date plus a number of days (`filed + SPLIT_TAG_DAYS`) and `between`; each operation neutral, run on PostgreSQL and MySQL, and added to the every-operation test
- [ ] Parity: on a disposable store loaded from the all-filers `company_fact`, the configured rows equal today's rows (count and every key), answers written into the test once
- [ ] Existing split tests (`tests/integration/test_company_split_silver.py`) pass unchanged against the configured build
- [ ] A changed value in `splits.yaml` (a ratio added, tolerance changed) changes the rows, shown by a test
- [ ] Python split code deleted; `rules check` passes
- [ ] Learning → skill: company-financials "stock splits" points at `splits.yaml`; or "none"
