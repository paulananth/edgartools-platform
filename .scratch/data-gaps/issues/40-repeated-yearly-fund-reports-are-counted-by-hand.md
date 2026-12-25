# Repeated yearly fund reports are counted by hand

Status: resolved

A fund company amends its yearly report, and each question had to pick one report per fund in its own query. The
graded run on gpt-6-luna (data-gaps 39) missed two such questions. The operator chose a view (2026-12-25).

One view, `silver_shown.ncen_fund_latest`: one row per fund and filing quarter, from its latest report. It helps the
questions on dismissed advisers and first reports; the other misses of that run are rules, a question and the grader.

## Parts

- [x] The view, built with the other views of the reader's schema from `infra/catalog-sources.json`; its test failed
  first (the view was not there) and passes (2026-12-25 07:47 ET)
- [x] Checked against expected answers on the hosted store: 242 dismissed advisers equal; first reports differ by 2 in
  one quarter, so "any report" questions stay on the table itself (2026-12-25 07:47 ET)
- [x] Rules point at the view; the private-fund one-row rules of data-gaps 39 are removed; the country question says
  which filing counts (2026-12-25 07:47 ET)
- [x] The view on the hosted store, imported by AutoOntology: 121 tables, verified, definitions fed, nothing missing (2026-12-25 08:08 ET)
- [x] The failed questions asked again: 10 of 10 right on gpt-6-luna; not a full run (2026-12-25 08:08 ET)
- [x] The view marks a fund first when any report of the quarter does; the adviser types are defined as stored, `Advisor` (2026-12-25 08:08 ET)
- [x] `Learning → skill`: auto-ontology, the `latest` views (2026-12-25 08:08 ET)
