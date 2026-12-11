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
- [x] The JSON trace becomes the input table's own rows: `company_measure_input` takes the measure's steps (`steps_of`) with its own select, as `company_line_item_input` does, in place of `measures.straight`. Verified with the part below (2026-12-10 20:52 ET)
- [x] A `values` entry read from a published RDM code set: `from: {code_set, version, sha256}`, the version read from the rules folder and refused unless its bytes are the pin; each column's `field` a code's own field, `properties.<name>`, or `crosswalk.<set>` and its `.match` (a row for each crosswalk into the set); a field no code holds, a bare `properties` or `crosswalk`, and a column with no name are refused. Tests failed first (7, each refused as not a rules file; then 4 more after review). The reader serves what `_countries` and `_rates` read (`crosswalk.iso-3166` and its match; `parent_code`, `valid_from`, `valid_to`, `value`); the measures' spec reading `corporate-tax-rates` and `sec-place-codes` is the parity part's, where a state's place code (67 of 308 crosswalk to a subdivision such as `US-PA`) finds its country by joining `iso-3166-countries` (code equal, or the code then `-`), the grammar having no split (2026-12-10 19:54 ET)
- [x] The code set's periods (deferred from 03), the code-set reader's first user: `company_line_item`'s refusals "line-items.yaml's periods name each line item once" and "... are financial-line-items' line items, each with its period, and no other", over the pinned version 1. Failed first: a period changed, a line item dropped, one added and one repeated, each checked `ok`; map tests 16, derived build 103, line items and splits on both stores 18 and 18, `rules check` 28 ok. Review (risky-reviewer: Standards, Spec, GoF): the repeated period, the extra line item and the reader's error paths fixed or tested; GoF leave it (2026-12-10 19:58 ET)
- [x] `company_measure` built from its spec: measures.yaml's lists as `values` (its pairs reshaped to rows; a list of plain values is a one-column table), the Company lookup (SIC, place of incorporation), the tax rates, place codes and countries as code-set values; a SIC is financial services when it is four characters within a range (compared as text: a cast would refuse a partition on a SIC that is no number); the measures step names no Python build, and `silver measures` is gone (`silver derive` builds it). Failed first: `test_company_measure_silver.py`, its answers written by hand, `Blocked: silver.company_measure declares no build`; the target test, the step still naming `build: measures`. Answer-key tests 9 and worker and target tests 39 on each store, the unit files that touch the change 1081, `rules check` 29 ok (2026-12-10 20:29 ET)
- [x] Review of `company_measure`'s build (risky-reviewer: Standards, Spec, GoF): invested capital whose parts had one currency and two empty ones gave no reason (a null value with none) and now says "mixed currencies"; place code B8, Antarctica, which ISO 3166 holds as a region, finds its country, so a filer there with no filed rate is "no statutory rate for the country and year"; `fcf`'s currency check written the same way. Failed first: both new answer-key cases (`'no concept filed' == 'mixed currencies'`, `'no country of incorporation' == 'no statutory rate...'`). Open for parity: the growth rate's 60-digit engine against the SQL's 40-place round; `measures.financial_services` keeps the ranges `measures.yaml` gives while the inputs are Python. GoF: leave it (2026-12-10 20:35 ET)
- [x] `company_measure_input` built from the same steps (`steps_of`), its rows each role's figure and each part a computed input was made from: `company_measure`'s build gains the steps `used` (each role, the line item it names and its year), `computed_part` (the line items each computed input is made from, `computed_from`, and ROIC's tax rate with its basis) and `input_row`; the measure_inputs step names no Python build, and the worker's Python-build path is gone. Failed first: the answer-key fixture built with `together=True`, `KeyError: 'company_measure_input'`; then the worker's rebuild, `Blocked: ... column value is empty in some rows` (a line item held with its null reason as a part), fixed and given its own answer-key case, which failed the same way first. Against the Python build on the answer key's companies: 642 rows each, none different. Measure and worker tests 29 on each store, target and derived build 115, `rules check` 30 ok (2026-12-10 20:52 ET)
- [ ] Parity on the disposable store: both tables equal today's rows, including every null reason, answers written once
- [x] The existing measure tests pass against the configured build: `test_company_measure_silver.py` builds both tables with `derived.run(..., together=True)`, 10 on each store (2026-12-10 20:52 ET)
- [ ] A changed ratio in `measures.yaml` changes the measure, shown by a test
- [ ] line-items.yaml's checks only `line_items.parse` makes are the spec's `refusals` (ticket 03 lists them; the code
  set's periods are done, above), each shown by changing one answer in a copy of the
  file, before the map's reader goes
- [x] measures.yaml's checks only `measures.parse` makes are the spec's `refusals`: each ratio and return names its measure and two line items of financial-line-items (pinned version 1) or computed inputs (`computed_from`); a ratio's two line items differ (a ratio of a line item over itself would give its input table two rows of one key; found by the inputs' review); growth series the same; windows above zero; a measure not meaningful for financial services is a ratio or a return; each measure once (a duplicate would give two rows of one key). A window that is not a whole number, and a name or version that is not text, the engine's check already refuses, typing each value. Each shown by changing one answer in a copy of the file (`test_measures_refusals.py`, failed first: 8 checked `ok`). Measure tests 10 on each store, unit 149, `rules check` 30 ok (2026-12-10 21:38 ET)
- [ ] A pattern test in the engine (`matches`, a full match of a literal pattern checked with the build), and the checks only it can make as refusals: a measure's name lower-case words; line-items.yaml's concept names and flag words; each version plain words
- [ ] Python measure code and `edgar_warehouse/financials/` deleted, and line-items.yaml's `code_set` with them (only `line_items.parse` reads it; the spec's pin is the one place); `rules check` passes
- [ ] Learning → skill: company-financials "measures" names the spec; or "none"
