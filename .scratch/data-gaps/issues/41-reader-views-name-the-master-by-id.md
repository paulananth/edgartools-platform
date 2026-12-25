# Reader views name the master by id

Status: open

A query reached a fund's or company's master through the identifier list. The operator: "you should be using id to
reference the master data"; the chosen way is the ids as columns of the reader's views, looked up when the view is
read, so no master id is stored on a silver row.

The graded run on gpt-6-luna scored 208 of 214 (2026-12-25) before this change.

## Parts

- [x] `latest` views carry their master ids; a private fund view, one row per fund and month (tests in
  `test_autoontology_reader.py`, 12 passed) (2026-12-25 08:59 ET)
- [x] Rules point at them, with one line each for three other misses of that run (2026-12-25 08:59 ET)
- [x] Contradictions removed from the rules, one metric and two worked queries (the registrant query listed 20 rows
  for 12 registrants), long rules shortened; contract tests 1049 passed (2026-12-25 09:26 ET)
- [x] The writing rule for token-efficient, non-contradicting instructions is in the semantic-views skill (2026-12-25 09:26 ET)
- [ ] Model-written text AutoOntology holds on the views: column descriptions, and a join on `series_id` it inferred
- [ ] The views on the hosted store, imported by AutoOntology
- [ ] The failed questions asked again
- [ ] `Learning → skill`: semantic-views, "Write the instructions as a numbered list"
