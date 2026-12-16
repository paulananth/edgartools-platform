# Six N-CEN date columns hold text such as 31-DEC-2025, not a date

Type: task
Status: open
Blocked by: none

## What to build

The profile of the hosted N-CEN silver tables found six columns that hold a date written as `DD-MON-YYYY` text (shape `99-AAA-9999` on every filled row), typed `VARCHAR`:

| Table | Column | Rows profiled |
|---|---|---|
| `ncen_filing` | `filing_date`, `report_ending_period`, `date_signed` | 3,371 |
| `ncen_registrant_valuation_change` | `date_of_change` | 311 |
| `ncen_fund_debt_default` | `default_date` | 4 |
| `ncen_unit_trust_divestment` | `divested_date` | 6 |

The platform's date rule: a date has one written shape, `YYYY-MM-DD`, and is typed `DATE`, converted once in the reader (the profiling skill's "Every date, number and identifier has one written shape"); a row that fits none becomes none and is counted. These six columns keep the filer's text, so they cannot be compared, ordered or used as a time role.

This is a change to a live feed: refining-rules owns it, and a change of a reader or a column type reprocesses the feed.

## Done when

- Each column is read with a declared `date_format` (`%d-%b-%Y`) into a `DATE` column, and a value that fits none becomes none and is counted.
- The silver tables are registered with the new type (a type change is a table change: the database-administration skill and the hosted reset decide how the hosted tables move).
- A `not_after` or time-role use of these dates is possible: `ncen_filing.date_signed` is not after `filing_date`, if the form says so.
- The 2025q4 to 2026q3 captured deliveries read with 0 values outside the shape.

## Parts

- [ ] Measure each column on every captured delivery: the shapes seen and the rows that fit none
- [ ] Write the failing test: a `DD-MON-YYYY` value is read as the ISO date, and a value of another shape becomes none and is counted
- [ ] Change the six readers and the silver specs (type `DATE`)
- [ ] Prove it on a disposable store with the real captures
- [ ] Learning → skill: data-profiling, "Every date, number and identifier has one written shape" (name the skill line this changes, or write "none")
