# How DataKitchen TestGen chooses tests from a profile (2026-12-14)

Primary sources: `github.com/DataKitchen/dataops-testgen` (Apache-2.0), release `5.189.4` (published 2026-11-20, commit
`7f8cab3b469569f987578bde83a4d1f7b9945ca2`), files under `testgen/template/`, and the product documentation at
`docs.datakitchen.io/testgen/`. It adds to `datakitchen-testgen-test-types-2026-11-02.md` (release `5.134.0`, the test types
and their parameters). That note says baseline types are filled from a profile and that this platform does not use that
workflow; this note records the rules that fill them: which profile result produces which test, how a column is classified,
which hygiene issues profiling flags, and how a score is made. Only GitHub and the documentation were read. No value
from any data set appears.

## Reading limits

- Every page and file came through a fetch tool that returned a model-written summary of the body. Wording below that is
  quoted is a fragment of at most 125 characters; the rest is paraphrased with the exact identifiers, operators and
  numbers the summary gave. To check a figure, read the raw file at the tag (`raw.githubusercontent.com/.../5.189.4/...`).
- The documentation pages state no profile-to-test mapping and no cutoffs for generation. The mapping is in the
  repository's SQL and YAML. The hygiene pages do state cutoffs, and the anomaly YAML files agree where both were read.
- Not read: `gen_standard_tests.sql` (the header of `gen_Distinct_Value_Ct.sql` names it as the file that generates the
  first constant type), the per-type documentation pages, the profiling mechanics pages, `data_chars`, `execution`,
  `prediction`. The folder `dbsetup_test_types` held about 57 files at this tag; the first 34 names were read verbatim, the
  count and the rest came from a summary. The 89 files counted in the earlier note were at release `5.134.0`.

## 1. Generation: a profile run selects tests

- Tests are generated "based on the latest profiling results for a table group" (Generate Tests page). A test type is
  generated when its profiling criteria match the data. Custom SQL tests, cross-table referential tests and timeframe
  comparisons are never generated.
- Each test type file carries `selection_criteria`, a SQL predicate over one row of the profile results (one column), or the
  word `TEMPLATE` with a `generation_template` file for a type that needs more than one row. `generation/gen_selection_tests.sql`
  inserts one test definition per matching column, skips a column the data steward excluded or that was dropped, and
  inserts only for a test type marked active.
- Generation sets group types: `Standard`, `Contract`, `Table Comparison`, and industry sets. A type lists the sets it
  belongs to.
- **Regeneration.** Unlocked auto-generated tests are refreshed and their parameters may change. A test whose
  `last_auto_gen_date` is older than the run and which is unlocked is deleted as stale. A test marked locked, and every
  manual test, is kept. A domain test can override a general one on the same column (`overrides`); the overridden
  auto-generated test is deleted.
- Severity is a per-type default (`Fail` or `Warning`); a suite can override it. A test that fails its own validation
  stays active and reports an error each run unless the suite is set to deactivate such tests.

### Selection criteria read (release 5.189.4)

| Test type | Generated when the column's profile shows | Threshold | Default severity |
|---|---|---|---|
| `Required` | `record_ct = value_ct` and `record_ct > 10`, and not an all-filled text column with no zero-length value | 0 | Fail |
| `Unique` | `record_ct > 500` and `record_ct = distinct_value_ct` and `value_ct > 0` | 0 | Fail |
| `Unique_Pct` | `distinct_value_ct > 10` and a functional type that is not a measurement | 0.5 (Cohen's h) | Warning |
| `LOV_Match` | functional type Boolean, Code or Category; frequent values present; `distinct_value_ct` from 2 to 10; `value_ct > 5` | 0 | Fail |
| `Pattern_Match` | functional type Attribute, DateTime Stamp, Phone, ID or Period; exactly one frequent pattern; `distinct_value_ct > 10` | 0 | Fail |
| `Email_Format` | the standard pattern found is EMAIL on a text column | 0 | Fail |
| `Min_Date` | a date column with a minimum date and `distinct_value_ct > 1` | 0 | Fail |
| `Future_Date` | a date column with `future_date_ct = 0` | 0 | Fail |
| `Constant` | template: in each of the last 5 profile runs `distinct_value_ct = 1`, `max_length < 100`, one baseline value, more than one run | 0 | Fail |
| `Distinct_Value_Ct` | template: `distinct_value_ct = 1` in every run | the latest count | not read |
| `Variability_Increase` | numeric measure; `distinct_value_ct > 10`; `stdev_value > 0`; `value_ct <> distinct_value_ct`; not a latitude or longitude name; not a consecutive sequence | 120 (percent of baseline standard deviation) | Warning |
| `Valid_Characters` | any text column; `active: N` at this tag, so never generated | 0 | Warning |
| `Row_Ct` | table template: only a table profiling found cumulative (it keeps every row) | the run's maximum `record_ct` | not read |
| `Dupe_Rows` | table template: any table with profiled columns | none | not read |
| `Schema_Conformance` | table template: a table declared in the version's metadata and present in the table characteristics | none | not read |

Type parameters (a threshold is the count of bad rows tolerated; the operator is `>` for most counting types) are in the
earlier note.

## 2. Classifying a column before choosing a test

`profiling/functional_datatype.sql` assigns each column a functional data type, in this order; a later step fills only
columns still unassigned.

1. Not enough data when `record_ct = 0` or `value_ct < 5` or every value is zero-length. Constant when `distinct_value_ct = 1`
   and more than 75 percent of rows carry a real value.
2. ID by column-name mask (`ID-SK` for a surrogate key mask).
3. Dates: Historical Date when 75 percent or more is older than 20 years; Future Date at 95 percent or more in the
   future; Schedule Date at 50 percent or more; otherwise a transactional date when the dates span time densely
   (more than 100 values and more than 20 distinct for the daily form); native `date` is Date Stamp and timestamp is
   DateTime Stamp.
4. Periods by name and value range (year 1900 to current year plus 20; quarter 1 to 4; month 1 to 12; week with 10 to 53
   distinct values; day of week with exactly 7).
5. Zip, Email, Phone, Address, State and City by standard pattern or by name together with value shape.
6. Person and entity names by name mask with average length and embedded-space bands.
7. Boolean from two-value pairs (no/yes, n/y, false/true, 0/1).
8. Code, ID, Category, Attribute or Description for text: 200 distinct values is the cutoff between Code and ID, and
   between Code and Category the cutoff is short values or mixed letters and digits.
9. Flag: 3 to 5 distinct values, length 2 to 7, alphabetic.
10. Fallback: Sequence (`max - min + 1 = distinct_value_ct`), Measurement kinds for numbers.
11. After assignment: `ID-Unique` for an ID column whose count equals its distinct count with `record_ct > 50`, and
    `ID-FK` for a column named like an `ID-Unique` column in another table.

Other classifications on the same profile:

- **Critical data element** (`cde_flagger_query.sql`): true only when more than 75 percent of rows carry a real value and the
  column's type fits its table's type (an entity table's names, places and codes; a domain table's categories and codes;
  a summary table's periods and measurements; a transaction table's transaction dates and measurements).
- **Key inference** (`infer_key_columns.sql`): a column with no null and every value distinct, not floating point, text
  up to 100 characters, a date only if a `date` type, a number only with scale up to 6 or no fraction. Ranked: a non-surrogate
  ID, then whole numbers, dates, text; then shorter average length, position, name.
- **Personal data** (`pii_flag.sql`): a risk letter A, B or C with a kind, from column-name words, pattern, and length
  bands (a name, a birth date, a demographic term, a card, a bank code, a tax or passport number, a licence, a medical term,
  a credential). A second screen applies only in a table that already has more than one flagged column.
- **Type suggestion** (`datatype_suggestions.sql`): only for `record_ct > 500` and a name not ending in `id`; a whole-number
  text column suggests an integer by length (up to 6 characters, otherwise a bigint); a decimal text column suggests
  a decimal with 18 digits and 4 places; text length is bucketed to tens up to 50 characters, then to twenties.

## 3. Hygiene issues profiling flags

32 issue types in four groups (type and format 14, missing data 5, value and pattern consistency 8, unexpected content and
dates 5). Each has a likelihood: Definite (a defect), Likely, Possible. Each anomaly file has `issue_likelihood`,
a `dq_score_risk_factor` and a prevalence formula (the fraction of records affected). Cutoffs the pages and files state:

| Issue | Cutoff or condition | Likelihood; risk factor |
|---|---|---|
| Small missing share | more than 97 percent present, not fully filled | Possible; 0.33 |
| Non-standard blanks | any zero-length value, or a placeholder word or run of filler characters in a non-numeric column | Definite; 1.0 |
| Potential duplicate values | more than 1000 distinct values and the most frequent value occurs 2 to 4 times | Possible; 0.33 |
| Column pattern mismatch | 2 to 4 patterns, the top pattern holds digits, the second is under 5 percent (letters in the top) or under 10 percent of the top | Likely; 0.66 |
| Boolean value mismatch | the top value is one of a pair and its partner is absent | Likely; 0.66 |
| Variant codings | 20 or fewer distinct values with recognised variants | Definite; not scored |
| Unlikely dates | before 1900-01-01 or more than 30 years ahead | Likely; 0.66 |
| Recency | the newest date in any date column of the table is over a year old (a six-month form exists) | Possible; not scored |
| Mostly numeric or mostly date text | over 95 percent | Likely |
| Divergent single value | most frequent value over 97 percent but under 100 percent | Possible |
| Numbers with units | over 50 percent of values contain digits and the top value matches a number with a unit | Possible |
| Unexpected numbers in text | under 3 percent numeric | Likely |
| Non-printing characters, leading spaces, quoted values, inconsistent casing, non-alpha names | any | Definite or Likely |

Each result carries a suggested action ("Review your source data and follow-up with data owners ..." or "Consider
cleansing ..."). A hygiene issue is a defect to look at; it becomes a test only when the type has a matching
test type.

## 4. Scores and monitors

- Score: `overall = profiling score x testing score`. Each of the two is the share of clean data points, built from
  each issue's or failed test's prevalence, combined across a column's issues "probabilistically, not summed" (formula
  not stated). Weights apply only when switched on: tables Entity 10, Domain 5, Bridge 5, Summary 1.5, Transaction 1;
  columns by role from 3 (identifier) down to 0.5 (description, constant, sequence). A dismissed issue, a result with status
  `Log`, and a monitor result do not count. Bands: green from 96 percent, yellow 91 to 95, orange 86 to 90, red below 86.
- Monitors: Freshness (built from the profile; weekend and holiday time is subtracted from the interval between updates),
  Volume (a prediction model that needs about 30 runs of training before it flags), Schema (every table; detection
  logic not stated), Metric (a SQL aggregate expression returning one number). Sensitivity is low, medium or high;
  the page recommends medium. Detection algorithms and numeric thresholds are not stated.

## Not found

- The probabilistic combination formula for prevalence; the personal-data multiplier; the per-type severity of
  `Distinct_Value_Ct`, `Row_Ct` and `Dupe_Rows`; the contents of `gen_standard_tests.sql`; the thresholds of the Volume
  and Freshness models; per-type documentation pages.
