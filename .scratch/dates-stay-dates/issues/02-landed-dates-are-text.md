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

- [x] Each yearly fund report spec and reader typed as a date: all four captured quarters read, rows equal to the held counts (3,371 / 23,859 / 4 / 311 / 6 / 1,029), every value a real date (2026-12-23 21:31 ET)
- [x] Termination date stored as the first of its month (operator, 2026-12-23): the source states month and year only; 1,029 rows read (2026-12-23 21:31 ET)
- [x] 13F acceptance time typed `TIMESTAMP WITH TIME ZONE`: every capture read, 416,937 filings as held, every time parses with a zone (2026-12-23 21:31 ET)
- [x] `bezalel silver drop <table>` drops one table and its registered spec together: tests in test_silver_writer_postgres.py (2026-12-23 21:31 ET)
- [x] Semantic views and declared questions that compare these columns as text updated: the view names `report_ending_period` a date; the declared questions' `CAST(filing_date AS DATE)` holds for a date (2026-12-23 21:34 ET)
- [ ] Review and merge
- [ ] The seven tables taken out of the mirror, dropped, registered again and added back to the mirror, before the load
- [ ] Forced load (operator, 2026-12-23: "drop, recreate and reload") of `ncen-filing-silver`, `ncen-fund-adviser-silver`, `ncen-fund-debt-default-silver`, `ncen-registrant-valuation-change-silver`, `ncen-unit-trust-divestment-silver`, `ncen-registrant-termination-silver` and `13f-filings`, with counts equal to those above
- [ ] Reader grants checked on the rebuilt tables, and AutoOntology synced and semantic views applied
- [ ] ~~The relationship columns traced to their writer and typed~~ deferred to ticket 03: `valid_from` is part of a key and the linking code matches periods on it
- [ ] ~~`period` and `published` typed as instants~~ deferred to ticket 03: keys, with dependents to list
- [ ] Learning → skill
