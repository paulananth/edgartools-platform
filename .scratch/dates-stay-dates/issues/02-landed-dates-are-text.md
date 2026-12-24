# Dates already landed as text

Status: open

Columns of `silver` holding dates as text, found on the hosted store by value (2,000 filled values a column,
at least nine in ten a date, 732 text columns read, 2026-12-23).

| Table | Column | Written by |
|---|---|---|
| ncen_filing | filing_date, report_ending_period, date_signed | yearly fund report specs |
| ncen_fund_adviser | advisor_start_date, advisor_terminated_date | yearly fund report specs |
| ncen_fund_debt_default | default_date | yearly fund report specs |
| ncen_registrant_valuation_change | date_of_change | yearly fund report specs |
| ncen_unit_trust_divestment | divested_date | yearly fund report specs |
| ncen registrant | termination_date | yearly fund report specs (no filled value sampled; by name) |
| thirteenf_filing | acceptance_datetime | the 13F reader reads it as text |
| relationship, relationship_path | valid_from, valid_to, last_seen | to trace: not written from a source spec |

The `period` and `published` columns of the drafted tables (75 specs) are dates as text too. They are time and
partition keys and the declared questions compare them with text, so they move in their own step, last.

## Checklist

- [ ] Each yearly fund report spec and reader typed as a date (after ticket 01 merges)
- [ ] 13F acceptance time typed `TIMESTAMP`
- [ ] The relationship columns traced to their writer and typed
- [ ] Each held table with a changed spec rebuilt from its capture by the data-operations rule, captures confirmed present first
- [ ] Forced load of the subpipelines those tables come from, named here before it runs
- [ ] Semantic views and declared questions that compare these columns as text updated
- [ ] ~~`period` and `published` typed as instants~~ deferred to a later ticket: keys, with dependents to list
- [ ] Learning → skill
