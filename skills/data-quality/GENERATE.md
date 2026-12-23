# Choose checks from a profile

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Use this when a part's profile exists (`findings.yaml` from [Data Profiling](../data-profiling/SKILL.md)) and the
question is which checks the part needs. The method is DataKitchen TestGen's: classify each column, then let the column's
profile result select the test types that fit it. The evidence is
`docs/research/datakitchen-testgen-generation-2026-12-14.md` (release `5.189.4`); the test types themselves are in
`docs/research/datakitchen-testgen-test-types-2026-11-02.md`. TestGen is a reference, never a second runner: the
engine's own test types run the checks, and a rule the engine has no test type for is a new test type ([Test types](SKILL.md#test-types-what-outside-standards-add-datakitchen-testgen)).

Every candidate below is a proposal that passes [the worth gate](WORTH.md) before it is written. A candidate that the table,
the reader or a declared link already enforces is not a check.

## The sweep: TestGen's practice, for every part

TestGen's checks are only as good as the sweep that selects them. For every part (a new feed, a live feed, a new quarter of a
delivery), in this order:

1. **Profile first, from the delivery itself.** Every check starts from a measured profile; none from a column name or a list.
2. **Select by criteria, column by column.** Walk the table of section 2 for every column and write each hit down as a proposal,
   with its carrier. A column the carrier already enforces (a key, a `nullable: false`, a reader's declared shape) is recorded as
   covered, not as a check.
3. **Read the hygiene cutoffs** (section 3), then the pairs and groups the one-column items cannot see: paired code columns whose
   shapes trade places, a group that must agree (`one_value`), dates that must keep their order (`not_after`), among them a business date and the date its filing was made, on every table that holds both.
4. **Measure on every captured delivery, not one.** Run the writer's own `checks.run` on each delivery's rows; a defect that
   appears in some quarters is the case a single sample misses. Write each count in the check's `why`.
5. **Plant a failing value for every check** and keep the test that failed before the check ([WORTH](WORTH.md) gate 5).
6. **Take a tolerance of 0** and `on_fail: flag`, unless the [decide table](SKILL.md#decide-the-table-decides-ask-only-what-it-cannot) settles otherwise.
7. **Record each rejected candidate with its reason** (section 6) in the ticket or PR, so the next sweep does not redo it.
8. **Regenerate drafts after a new profile; never overwrite an approved rule** (section 4). A new delivery reruns steps 2 to 4.

## 1. Classify the column, then choose

A check follows from what the column is, not from its name alone. TestGen assigns a functional type first, in a fixed
order, and a later step fills only a column still unassigned: not enough data, constant, identifier by name, dates,
periods, address-like and contact values, person and entity names, boolean, code or category or identifier or
description for text, flag, then sequence and measurements for numbers. The cutoffs a profile needs to do the same are
in the note. Record the class beside each column in `findings.yaml`; every rule below reads it.

A **critical data element** is a column more than 75 percent filled whose class fits its table (an entity's names,
places and codes; a transaction's dates and measurements). Its checks come first and its failures are not left to a
tolerance.

## 2. What a profile result selects

TestGen generates a test when the column's profile matches the type's criteria. Read each row as a proposal to put to the
operator; the platform check that carries it is named, or "new test type" when the engine has none.

| Profile result | Proposal | Platform carrier |
|---|---|---|
| Every row filled, more than 10 rows | the column is required | silver: the column is `nullable: false` and the table refuses a null, or `not_null` on a column that may be empty; MDM: `present@1` |
| Distinct count equals the row count, more than 500 rows | the column is unique | the table's key; no check. Columns that are not the key: `unique` (within a delivery) |
| Boolean, code or category with 2 to 10 distinct values and more than 5 filled | a closed list | `in_set`, values from the rules or the reference store, never copied from the sample |
| One frequent pattern, more than 10 distinct values, in an attribute, date-time, phone or identifier | a pattern | MDM `pattern@1`; silver `pattern` on a text column (a regular expression matched in full) |
| An email pattern found in a text column | an email shape | `pattern@1` |
| A date column whose minimum is plain and no date lies ahead | a lower bound; not in the future | a lower bound is `at_least` and an upper bound `at_most` on a number column; a date bound and "not in the future" are a new test type when a rule needs one (`not_after` compares two columns of a row) |
| A number whose size jumps K or KK times for one period and comes back | the figure is in the unit of its series | `out_of_scale`, one check for each side |
| One distinct value in every recent profile | the column is constant | `in_set` with one value |
| A profile that shows every row kept (a cumulative table) | the row count never falls | per-delivery evidence (`records`), see [MDM execution evidence](SKILL.md#mdm-execution-evidence) |
| Earlier deliveries of one size, within a narrow band | the delivery's size stays in the band | `row_count` with the band's minimum and maximum, from the counted deliveries |
| Earlier deliveries always hold a date within a few days of their own | the newest date is recent | `newest` with that number of days, from the profile |
| A placeholder word, a run of filler characters or an empty string in text | a stand-in the column must not hold | `placeholder@1` or the fix `blank_values@1` |
| 20 or fewer distinct values with variant spellings | one definitive code list | `in_reference@1` on the code set |

A numeric spread or distinct-count drift type (a mean shift, a change of standard deviation, a distribution shift) needs
a baseline of earlier runs. The platform keeps no such history; leave these out of a first set.

A TestGen threshold is a count of bad rows tolerated; for most types it is 0. Take 0 unless the profile shows rows that
break the rule on a delivery the operator has called clean. A TestGen default severity (Fail or Warning) is a hint
only; `on_fail` is decided with the [decide table](SKILL.md#decide-the-table-decides-ask-only-what-it-cannot).

### Write a pattern check

TestGen's `Pattern_Match` is for an identifier, period, date-time or attribute column with exactly one frequent pattern
and more than 10 distinct values; with 2 to 4 patterns it raises a pattern mismatch instead of a test. Follow that, and
measure before writing:

1. **A column with 10 or fewer distinct values is a code list** (`in_set`, values from the reference store), and a
   column whose values take many shapes (a form type such as `10-K`, `10-K/A` or `SC 13G`) has no pattern: leave both
   out of `pattern`.
2. **Take the shape from the standard of the value** (an accession number is ten digits, two digits, six digits), not
   from the commonest shape of the sample. The profile's shape is a start, never the regex.
3. **Measure the regex on the delivery first**, counting the rows outside it grouped by their own shape (letters `a`,
   digits `9`). A second shape the data really holds (a period that is a day or a span) goes into the one regex, and the
   check's `why` names both. A second shape that is a defect stays a failing row. Which one it is, is the operator's to
   decide; TestGen would generate no test for it.
4. **Threshold 0 and `flag`**: any row outside the regex is counted and lands. An empty value passes; `not_null` reads it.
5. `pattern` reads a text column. A number column's bound is `at_least` or `at_most`.

## 3. Hygiene issues rank the defects

Profiling flags a defect with a likelihood (definite, likely or possible) and measures its prevalence, the share of
records it touches. TestGen weights prevalence by 1.0, 0.66 or 0.33 for those three. Rank findings by prevalence times
that weight, so a definite defect on a few records outranks a possible one on many. The cutoffs it uses are starting
points to measure on this data, not truths:

- a column 97 percent or more filled but not fully, or one value on 97 percent or more but not all rows;
- text that is over 95 percent numbers or dates, or under 3 percent numbers, or over 50 percent digits;
- two to four patterns with the dominant at least 95 percent;
- a column over 1000 distinct values whose commonest value occurs two to four times;
- a date before 1900 or more than 30 years ahead, or a table whose newest date is over a year old;
- leading spaces, quotes, non-printing characters, inconsistent casing, a placeholder for none.

A hygiene issue becomes a check only through section 2. Otherwise it stays a finding for the data owner.

## 4. Drafts stay drafts

TestGen refreshes generated tests when the profile changes and keeps a locked or manual test. Do the same: a generated
draft never replaces an approved rule, and a rule the operator approved is the locked one. When a more specific approved
rule covers a column, drop the general draft on that column. After a new profile, regenerate the drafts, not the approved
rules, and list what changed for the operator.

## 5. Other classes the profile gives

- **Sensitivity.** TestGen's personal-data screen reads the class, the name and the pattern and gives a risk letter and a
  entity type (a name, a birth date, a demographic term, a card or bank number, a tax or passport number, a medical term, a
  credential). Use it to propose the `sensitivity` of each field; the steward decides.
- **Key.** A column that is wholly filled and wholly distinct, not floating point, ranks by identifier class, then whole
  numbers, then dates, then text. Use it to propose a silver key, never to set one.
- **Type.** Text that is wholly numbers or dates suggests a tighter type. It feeds the column type at onboarding.
- **Score.** TestGen scores data as profiling share times testing share, weighted by table and column role. The platform
  reports counts and evidence; it builds no score.

## 6. Profile findings that are no check

A profile of a silver table proposes more than it should carry. Read each item with its rows before it becomes a check:

- **No failing row** in any item: write "none found in N rows" and no check ([WORTH](WORTH.md)). A table to be Certified states that
  as a `dq_review` in its silver spec: `profiled` (the day), `rows` and `findings: 0`: no person signs it (operator, 2026-12-16: "We can not be people dependent"); `findings` is the count of profile items with failing rows that this section does not dismiss. It has no expiry: the next
  profile is started by AutoOntology (a change in what it reads) or by a skill (a new delivery, `compare`), and a defect it measures
  then becomes a check, never a review.
- **`carried_value_disagrees` on an entity cut from a transaction part** (a holding's attribute that differs row by row, such as a
  discretion or a voting right): the attribute belongs to the row, not to the entity the profiler found inside it. No check.
- **`hierarchy_invalid` where the lower level is a measure** (a rate or an amount under a code): a measure varies by date and is no
  level of the code. No check.
- **`check_digit` on a table whose identifier a Security or other master owns**: the master's Dataset Contract checks it, and a silver
  check would count the same rows twice.
- **`placeholder` on a code column of a silver table**: the filers' own word for none (an "N/A") reached the table. The cure is nulling
  the stand-in in the source rule ([refining-rules](../refining-rules/SKILL.md)); the check, a `stand_in`, then proves none is left.
  Report its rows and name the rule that should null it; do not flag a stand-in the source gives on purpose.
- **A hosted table is profiled where it lives**: `env:<VARIABLE>#<schema>.<table>` through the data-profiling skill's own command,
  never an export script; one run for each table, each into its own private folder.
- **`shape_outlier` on a designed key or a number family** (a key made from a filing and a series, with the filing and the registrant
  when no series is named; a file or release number with an older form): each outlier is a form the source gives on purpose. No check.
- **`placeholder` on a text, address or amount column** (a name, a city, a commission): the filer's N/A is the form's own answer
  and no join depends on it. A `stand_in` is for an identifier column (an LEI, a CRD number, a file number, a series), where the
  count of those with none is what a steward reads.
- **`link_not_found`**: the comparison with another store is new code; list it for a ticket and write no check.

### What the profile's items do not show

The profiler raises items from one column at a time, and TestGen generates a `Pattern_Match` only for a column with exactly one
frequent pattern. A defect that moves values between columns appears in neither.

- **Paired code columns** (a state and its country, a currency and its country): read the shape shares of both. Two columns whose
  dominant shapes trade places on the same count of rows hold each other's values: a swap. Count it on the captured members of every
  delivery (the reader reads by header name, so a swapped file shows in the capture), then write one `pattern` for each column, the shape
  taken from the standard (a state is an ISO 3166-2 code, a country two characters), on every table that gives the pair. The cure belongs in the reader: `coalesce` over `transform` with `regex_extract` reads each column by its shape (a subdivision has a hyphen, a country has none), so a right file passes unchanged.
- **A TestGen type the profile selects and the data passes** (a Y/N or true/false list, a column the run or the reader fills such as
  `period` or `published`, a required column whose carrier is the schema's `nullable`, a constant over a handful of rows, a unique
  column of a delivery that holds amendments): 0 failing rows and no join reads it. No check ([WORTH](WORTH.md)).
