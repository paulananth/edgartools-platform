# Reading every security name takes longer than a chat query may

Status: open

Found grading AutoOntology (2026-12-24), hosted store, read-only login: ten names by key take 1 ms; counting all
153K security names takes 16 s. `master.security` builds each name from the record's JSON and applies the masking
pattern on every read. Questions that join holdings to every name ran 190 to 675 s with retries and one fell back to
identifier codes; the chat stops a query at 30 s.

## Checklist

- [x] Measure where the time goes: reading the JSON or the masking pattern. Hosted store, reader login, 459K security
  rows: rows alone 3.3 s, with names 15.6 s; the mask over names already read adds about 0.3 s. A declared holdings
  query that looks names up by key takes 15 s (2026-12-24 22:21 ET)
- [x] Ruling: no JSON columns (operator, 2026-12-24: "we already said no json columns"): the name is not made cheap by
  reading the JSON faster (2026-12-24 22:21 ET)
- [ ] A golden record's field values in columns, not in `golden_record.body`
- [ ] Make the name cheap to read, the masked result unchanged
- [ ] The holdings questions' queries inside the time limit, timed before and after
- [ ] Learning → skill
