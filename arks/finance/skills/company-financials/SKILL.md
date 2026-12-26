---
name: company-financials
description: The operator's rules for company financials - which reported figure silver keeps, how a fiscal year is keyed, how a changed year end is handled, how standard line items come from reported XBRL concepts, and how CAGR and the fundamental measures are defined. Use before changing how company facts are read, mapped to line items or turned into measures, or when answering what a financial figure means.
---

# Company Financials

> Part of the **data-platform** skill set. data-onboarding and refining-rules
> say *how* to change rules; this skill says *what* a company's financials
> must be. Every rule here is an operator ruling, dated; change one only on the
> operator's words, and record them here.

It answers: **which figure is a company's figure for a year, and how is each
measure computed from it?**

## Status of each rule

The tables named below in words are declared by the `silver-*.yaml` specs of `sources/sec.company-facts/`.

Every rule here is **live**: built in silver (the filed fact table, the line item table,
the measure table) and proved by the cohort proof, which the operator
accepted. The proof ran the installed
commands over 368 filers once, with its final checks: every filed line item equal
to a fact of its filing, every measure's inputs stored line items, no empty value
without a reason, the hand-checked answer key equal. A rule changed after that
proof is live only once its own change is proved
([mdm-engineering](../../../../skills/mdm-engineering/SKILL.md), "Choose the cheapest proof").

## Hard stops

| Never | Instead |
|---|---|
| Propose a financials rule from the captured data alone | Read research 02 (`.scratch/company-financials/research/02-vendor-standards.md` in the repository) first and follow the outside standard unless the operator rules otherwise |
| Key a year on the filing's `fy` or `fp` | Key it on the period's end date (below) |
| Overwrite a figure when a later filing restates it | Keep every filed copy; the latest is the default (below) |
| Fill a missing year from a nearby year | Null, with its reason |
| Send a request to the SEC or a data provider | Captured files only; a new request needs the operator's permission for that request |
| Type a financial column `integer`, `int`, `float`, `double` or `real`, in a silver spec, dbt, Python or the engine, or read a filed figure as a float | A whole number (CIK, year, window, count) is `bigint`; a figure, ratio or measure is a big decimal (`decimal(38,10)`, Python `Decimal`, exact text from the engine: `big_numbers: text` and `decimals: text`, or a JSON reader with `parse_float=str`). No float anywhere between the filed text and the stored value, even where no captured figure loses a digit today |

## The time model (decided)

- **A figure comes from a financial report, never a proxy or information statement** (any form of Schedule 14A or 14C). Its
  pay table repeats net income, often in millions and unscaled, and it is filed after the annual report, so as the latest copy
  it would replace the audited figure. The filed fact table keeps its facts; the line-item build reads none.
- **Every filed copy is kept; the latest is the default**. Silver keeps each filed figure, as of its
  period (start, end) and as at its filing (filed date, accession number). Measures use
  the latest-filed copy; the first-reported figure can be read back from the kept copies.
- **Share counts and per-share figures are on the latest share basis.** A filing restates only the years it
  shows, so a latest copy filed before a stock split is on the old basis. A split is the first filing that restates
  a company's share counts by one whole ratio (the split table); the filed ratio tag alone is not trusted, since
  it is often missing, wrong or inverted. The ratios, the tolerance, the least restated counts and the days a filed
  ratio may follow are `sources/sec.company-facts/splits.yaml`; change them there, never in code. A copy filed before a split is multiplied (a count) or divided (a
  per-share figure) by the ratios of every split filed after it, by the copy's filing date, never the period's;
  currency totals are never adjusted. The filed figure stays in the filed fact table, found by the line item's filing and
  concept; the ratio is the split table's.
- **A year is keyed on the period's end date**, by Compustat's FYEAR: a year ending June to December is that calendar year's,
  one ending January to May the previous year's, so a 52/53-week year ending on
  1-3 January stays in its year. A period is annual when it is 364–371 days long, counting
  its first and last day (`end − start + 1`): a 52-week year is 364 days, a
  53-week year 371. CAGR counts
  years, not days, so a 53-week year keeps its extra week.
- **A changed fiscal year end, Compustat-style**. A transition period is kept as filed but is
  not a year. When two annual periods fall in one fiscal year, the year is the
  one an annual report (10-K, 20-F, 40-F) covers as its own fiscal year; a
  12-month period seen only as a later comparative is kept as filed but is not a
  year. When both or
  neither are reported, the later one (the new year end). A window that needs a
  year with no annual period gives null with the reason "fiscal year changed",
  and a missing figure in a year that has one gives "missing year".
- **No figure before its period ends.** A figure filed before its period ended is what the company expected (an amount
  for a year still to come, a forecast): it gives no line item and opens no fiscal year, so "the latest year" is always
  one a filing has reported.

Evidence and sources: `.scratch/company-financials/research/02-vendor-standards.md`, section 1.

## Standard line items (decided)

- **The line items** (current assets and liabilities, pretax
  income and income tax, and dividends paid, buybacks and dividends per share
  are each their own). Each is an ordered list of reported concepts, in
  `sources/sec.company-facts/line-items.yaml`. Where the Fundamental Accounting
  Concepts state a Try Order, that order wins:
  cost of revenue tries `CostOfRevenue` first, then `CostOfGoodsAndServicesSold`,
  `CostOfServices`, `CostOfGoodsSold`.
- **First present wins:** for each company and annual period, the first concept
  with a fact for that exact period, using the latest-filed copy. The chosen
  concept and accession number are recorded beside the figure (`line_item_amount`). Each row names its `statement` (balance sheet,
  income statement or cash flow), set per line item in `line-items.yaml`; a figure's column is named for what it holds in each table
  (`reported_amount`, `line_item_amount`, `term_amount`, `measure_value`, `input_value`).
- **Computed fallbacks** (the standard's impute rules: net income = `ProfitLoss`
  − NCI net income; parent equity = equity including NCI − `MinorityInterest`;
  gross profit = revenue − cost of revenue; liabilities from liabilities and
  equity; total debt from its parts) only those the map lists, each
  value marked `computed`, its terms rows of the line item input table.
- **Revenue keeps the standard order** (`Revenues` first), with a data-quality
  rule that flags a period where the chosen revenue is smaller than another
  revenue total filed for it (another unflagged concept of its list, same
  unit: never an industry kind), for a steward. A total the same filing states
  for the period, more than twice the chosen figure, is taken in its place, its
  `basis` "larger total filed", and the load counts both (operator, asked "When
  the same filing holds a total more than twice the picked one": "Yes, over
  2x"). The limit is `switch_over` in `line-items.yaml`. Goods sales and
  services sales filed alone are totals of the list, after every other: they
  stand where nothing else is filed or take the place of a figure less than
  half of them (under the ruling "fix the data first").
- **A figure far out of the scale of its own years is flagged, never changed**: 500 times or more both nearest years, or a
  500th or less of both (`out_of_scale` in the line item table's spec). It is mostly a filer's unit slip, K or KK times out, and it
  lands as filed. Share counts lead the flags, so read a per-share figure of a flagged year against the report first.
- **A lender's total debt can leave out its consolidated trusts' debt.** The standard counts it (research 02, section 2), but a
  report that gives it only by dimension puts none in company facts, so the series breaks and no order of concepts mends it. Judge such
  a lender on its total liabilities.
- **A missing line item** is empty, with the reason "no concept filed", and
  counted per line item.
- **The line items are an RDM code set**: `financial-line-items`, 23 codes with label,
  definition and period (duration or instant), crosswalked to the `us-gaap`,
  `ifrs-full` and `dei` concepts each tries (a computed value's terms stay in
  the map). The rules file `sources/sec.company-facts/line-items.yaml`
  names those codes and holds the order, the flags and the fallbacks as flat
  tables (`entries` in position order, `terms`, `flags` with their match type,
  `periods`), each row a mapping naming only the columns it uses; the build's
  refusals hold the codes and periods equal to the code set, and a test holds its
  crosswalk equal to the concepts `entries` tries: a concept added to the map
  is a new version of the code set. The taxonomies are not loaded into RDM, and a
  concept's label and description stay out of silver: the same text on every
  fact of the concept is reference data, never a row field, and no analysis
  needs it. Analyses
  read the line items (labelled by the code set) and the measures.
- **The map is rules configuration, and so is the build**: a reviewed YAML file beside the source names each line
  item, its concepts in order, any computed fallback and its flag. The line item table's spec declares the build that
  reads those tables as they are (`from: {file, at}`) and the facts and splits it reads; the engine evaluates it one
  company at a time, and the line item input table takes the same steps (`steps_of`) with its own select. A change to
  the map is a change to the build: registering it names every company, and the next build chooses again. The
  spec's `refusals` check the map whenever the rules are checked: a period other than RDM `financial-line-items`' (the
  build reads the pinned code set), a name, a taxonomy, a position, a flag or `as_of` that breaks a rule of the map
  refuses it before any company is built.
- **A cover-page figure is read from the year's own annual report, at its own
  date**: the
  shares-outstanding fallback takes the cover-page count filed in the annual
  report covering that year, its `basis` "cover-page date", its date on its input row
  (`as_of: report` in the map, on a balance line item only); never a copy dated
  on the year end from another filing. An amended annual report, filed later,
  wins; one filing no annual facts (a Part III amendment) covers no year, so its
  cover count is not read.
- **A concept of another taxonomy than the year's is named with its taxonomy**
  (`dei:EntityCommonStockSharesOutstanding`), since the row's `taxonomy` is
  the year's.
- **Ties the rulings leave open** (measured on the cohort): an
  annual report filing as many facts for two annual periods covers the later
  as its own year; one filed copy in two units keeps the unit its filing uses
  most (its reporting currency), then the unit's text. The query and the answer
  key break them alike.
- Figures in the reporting currency with its ISO code (below).

Evidence and sources: `.scratch/company-financials/research/02-vendor-standards.md`, section 2.

## Measures (decided)

- **Stored, built from silver**: one row per company, measure, fiscal year and window, carrying
  the definition's version, its inputs rows of the measure input table; definitions are rules configuration;
  raw ratios, no truncation or smoothing.
- **Returns in both forms**: ROE, ROA and ROIC on
  the average of start and end balance (WRDS) and on the beginning balance
  (Damodaran), as two named measures. Null with a reason when a balance is
  missing or the denominator is zero or negative.
- **CAGR** over exactly 1, 3, 5 and 10 annual years. "Not meaningful" when the first or last value is zero
  or negative; null with "missing year" or "fiscal year changed" when an
  endpoint is missing.
- **An average balance needs both balances**: a return on the average balance
  is null, "missing year" (or "fiscal year changed"), when the prior year's
  balance is missing, as the beginning form is.
- **ROIC's tax rate** is income tax over pretax income; when pretax income is
  zero or negative, or that rate falls outside 0–100%, it is the statutory rate
  of the filer's country, from RDM's `corporate-tax-rates`. The country is the filer's place of incorporation through the
  pinned `sec-place-codes` ISO crosswalk (a subdivision such as US-PA reads as
  its country); the rate is the child code whose year holds the fiscal year's
  end, the combined central and sub-central rate, divided by 100.
- **Definitions**: ROIC after tax on debt +
  equity − cash; FCF = operating cash flow − capital expenditure; per-share on
  the latest-filed series.
- **Proved** per measure and per null reason against the hand-computed answer key
  (`.scratch/company-financials/answer-key/`).
- **Built by its spec over the line items**: `measures.yaml` names each
  ratio, return and growth series, read by the measure table's spec as values; the
  engine evaluates the build one company at a time over the line item table, and
  reads the filed fact table only to find a year that holds two annual periods. What
  `measures.yaml` and `line-items.yaml` may hold is the specs' refusals. Every
  figure is exact: compared with SQL, a quotient of a large value can differ at
  the tenth place, because PostgreSQL's division keeps fewer places; the engine's
  figure is the exact one.
- **One list of null reasons**, the same in the spec and the answer key: no concept filed, missing year, fiscal year changed, mixed currencies,
  denominator zero or negative, not meaningful (growth from or to zero or less),
  not meaningful for financial services, statement format unknown, no country
  of incorporation, no statutory rate for the country and year. A measure
  checks the format first, then a missing input, then mixed currencies, then
  its denominator. A computed input (free cash flow, invested capital) whose parts
  are in two currencies is missing with the reason "mixed currencies", never
  "no concept filed". A new reason is added to all three at once.
- **The statement format and country come from the Company master**: the build's
  lookup reads each filer's SIC and place of incorporation (MDM and silver are
  separate databases); the place code's country and the statutory rates are RDM's
  pinned `sec-place-codes`, `iso-3166-countries` and `corporate-tax-rates`.
  A filer with no Company master has no format: a measure that depends on it is
  null, "statement format unknown"; every other measure is computed.
- **Work a growth rate well past 10 places**: the engine's `ln` and `exp` keep 60
  digits; 16 digits miss the tenth decimal on a large rate. Compare with an answer key rounded once, as silver stores it: a key
  rounded to 12 places and then to 10 moves the last digit.

Evidence and sources: `.scratch/company-financials/research/02-vendor-standards.md`, section 3.

## Reading company facts (decided)

- **Configured reading only**: a
  source-extract contract, no Python custom step. It is
  `sources/sec.company-facts/facts.yaml`. Its
filed fact table gives one row per filed fact through the engine's generic `nest`
  iteration, the rows silver's filed fact table lands.
- **The filer's CIK is filed two ways**: a JSON number in some files, digit text
  (zero-padded) in others (262 and 105 of the cohort). `integer` reads both as
  one bigint; never key on its spelling.
- **A wrong shape of what is read refuses the file, never drops it**: document assertions
  require facts and a CIK wherever there are facts, and the filed fact table's
  `nest` refuses a taxonomy or a concept's `units` that is not an object. A filer with no facts (an empty object) lands
  nothing.
- **No list of taxonomies**: the filed fact table walks every taxonomy the file holds with
  `nest`, carrying taxonomy, concept and unit onto each fact, so a new SEC
  taxonomy loads with no change (operator, 2026-12-22: "adding new taxonomy should
  not need a pr"). Only a wrong shape refuses a file.
- **A concept with no facts** lands and flattens to nothing.
- **A number beyond exact 64-bit** is kept as exact text: declare
  `big_numbers: text` on the figure (`reported_amount`). Never round it; without the option the file is
  refused (`value_number_range`). With it, all 368 captured files read.
- **Every decimal figure is a big decimal**: declare `decimals: text` on the
  figure too, so one with a decimal point reaches
  silver as its exact filed digits, never through a float. No decimal figure captured loses a
  digit through a float today; the rule holds anyway.

## Currencies, IFRS and industry formats (decided)

- **Reporting currency with its ISO code beside each figure**; never convert. A measure whose
  inputs mix currencies is null with the reason "mixed currencies". USD
  conversion needs an exchange-rate source: a new provider, its own ticket.
- **IFRS mapped into the same line items**: an ordered `ifrs-full` list beside each `us-gaap` list in
  the rules YAML; a filer is read from the taxonomy it files in. The lists are
  research 04: IFRS taxonomy
  elements, first present wins; operating income empty where a filer presents
  none (IAS 1 defines none); lease liabilities never added to total debt; the
  taxonomy read period by period, since a filer can move between the two.
- **One item set, flagged by kind**: a value from an industry concept carries its kind (bank,
  insurer, REIT, utility). Each filer has a format, industrial or financial
  services, from its SIC code (6000–6199, 6300–6411 are financial services),
  as Compustat keeps `INDL` and `FS`. A measure meaningless for financial
  services (gross margin, ROIC, total debt and its ratios, and the current
  ratio, since a bank presents its balance sheet by liquidity) is null with the
  reason "not meaningful for financial services". Operating margin follows its
  inputs.

## Silver tables and their review (decided)

- **The tables**: the filed fact table (every filed fact, append, keyed on the
  measured eight columns), the line item table and the measure table (each built
  by its spec's build), each with an input table built from the same steps
  (the line item input table, the measure input table), one row per term or figure
  read. No silver column holds JSON: a list is a child table, a fixed set of
  words is columns. The line item table holds one row per company, line item and
  fiscal year, the latest copy, so CAGR is a plain join on `fiscal_year`; every
  filed copy stays in the filed fact table (one system of record).
- **Review every ruling before a spec or a build**: each ruling in this skill
  reaches the spec, the reader, the line items and the answer key. A review
  once found a spec waiting on
  too few rulings, a build still offering a custom step, an answer key without
  the IFRS, financial-services, mixed-currency and changed-year-end cases.
- **The statement format is read from Company, never copied onto a row**: it
  comes from the Company master's SIC code, and is "unknown" until Company is
  mastered.

## Running the facts through Bookkeeping

`sec.company-facts` has one Bookkeeping target, `silver`: `facts` (`source.read`,
filers' files in slices of at most 8 MiB), `land` (`silver.land`: the
reading's filed fact table into silver, once per filer file), `splits`, `line_items` and
`measures` (`silver.derive`), and `processed` (`journal.record`). A load that is one of several defers the derived
builds, and the finish builds them once (`silver derive`). The Change Journal skips a file recorded under the same
rules and content, and a changed facts rule is a new processing identity; a changed split, line-item or measure rule is a changed build, which rebuilds its own table when it is registered and reads no file again. A run with no changed
file does not start. The splits, the line items and the measures are declared builds: in a store that holds the change
list they rebuild only the companies a delivery changed, landing them within those companies, and each table with its
inputs table comes from one evaluation.

## RDM code sets and their sources

Reloaded from `rules/reference/published/` by `scripts/dev/reload_rdm.py`; the words of each are in
`WORDS` there.

| Code set | Source | Ticket |
|---|---|---|
| `financial-line-items` | internal: the line-item map `sources/sec.company-facts/line-items.yaml` | 46 |
| `corporate-tax-rates` | OECD Corporate Tax Statistics, dataflow `OECD.CTP.TPS` `DSD_TAX_CIT@DF_CIT` 2.0 (combined central and sub-central statutory rate) | 133 |
| `sec-sic-codes` | the SEC's company submissions: 407 SIC codes, each with its one description; `0000` kept invalid | 129 |
