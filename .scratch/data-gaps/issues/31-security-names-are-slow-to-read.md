# Reading every security name takes longer than a chat query may

Status: open

Found grading AutoOntology (2026-12-24), hosted store, read-only login: ten names by key take 1 ms; counting all
153K security names takes 16 s. `master.security` builds each name from the record's JSON and applies the masking
pattern on every read. Questions that join holdings to every name ran 190 to 675 s with retries and one fell back to
identifier codes; the chat stops a query at 30 s.

## Checklist

- [ ] Measure where the time goes: reading the JSON or the masking pattern
- [ ] Make the name cheap to read, the masked result unchanged
- [ ] The holdings questions' queries inside the time limit, timed before and after
- [ ] Learning → skill
