# company_measure and company_measure_input are built from their specs and measures.yaml

Type: task
Status: open
Blocked by: 01, 03, 10

## Question

Move `measures._steps`, the windows and growth rules, and the company statement-format read into configuration.

## Design to implement

- Written in ticket 01's structured form, never SQL text (the platform is database neutral).
- The two specs carry `build.steps` over `company_line_item`: ratios, returns (average and beginning forms), growth
  rates, `fcf`, `operating_income_after_tax`, `invested_capital`, the null reasons in their stated order (not meaningful
  for financial services, missing input, mixed currencies, denominator zero or negative). The ratio, return and growth
  lists come from `measures.yaml` as `values`.
- The financial-services test (SIC 6000-6199, 6300-6411) and the tax-rate-by-country table (`_countries`, `_rates`)
  become `values` in `measures.yaml` or a rules reference; the company's SIC and country come from a `build.lookup` on the
  Company master (ticket 01), replacing `from_company`.
- Delete `measures.py` once proven; `financials/` is removed (also `sql.py`, `__init__.py`).

## Parts

- [x] The grammar gains what this build needs and lacks (found by ticket 01's review): `exp` and `ln` (compound growth), a join with no condition (the growth windows), the month of a date; each operation evaluated by the engine (ticket 10) and added to its every-operation test. Verified: ticket 10's engine holds each, tested in `crates/source-contract/tests/derivation.rs` (`month`, `ln`, `exp`, `on: true`) (2026-12-10 19:54 ET)
- [ ] The JSON trace becomes the input table's own rows: `company_measure_input` takes the measure's steps (`steps_of`) with its own select, as `company_line_item_input` does, in place of `measures.straight`
- [x] A `values` entry read from a published RDM code set (`corporate-tax-rates`, `sec-place-codes`): `from: {code_set, version, sha256}`, the version read from the rules folder and refused unless its bytes are the pin; each column's `field` a code's own field, `properties.<name>`, or `crosswalk.<set>` and its `.match` (a row for each crosswalk into the set); a field no code holds is refused. Tests failed first (7, each refused as not a rules file): rows, pin, four misspelled fields, two crosswalk sets. A state's place code crosswalks to a subdivision (67 of 308 to `US-PA` and the like) and the grammar has no split: the build joins `iso-3166-countries` (code equal, or the code then `-`) when the measures read it (2026-12-10 19:54 ET)
- [x] The code set's periods (deferred from 03), the code-set reader's first user: `company_line_item`'s first refusal, "line-items.yaml's periods are financial-line-items' line items, each with its period, and no other", over the pinned version 1. Failed first: a period changed and a line item dropped each checked `ok`; map tests 14, derived build 99, line items and splits on both stores 18 and 18, `rules check` 28 ok (2026-12-10 19:54 ET)
- [ ] Parity on the disposable store: both tables equal today's rows, including every null reason, answers written once
- [ ] The existing measure tests pass against the configured build
- [ ] A changed ratio in `measures.yaml` changes the measure, shown by a test
- [ ] line-items.yaml's checks only `line_items.parse` makes are the spec's `refusals` (ticket 03 lists them; the code
  set's periods are done, above), each shown by changing one answer in a copy of the
  file, before the map's reader goes
- [ ] Python measure code and `edgar_warehouse/financials/` deleted; `rules check` passes
- [ ] Learning → skill: company-financials "measures" names the spec; or "none"
