# A hundred more business questions

Status: open

Operator, 2026-12-24: "create 100 new questions using the business question generator skill and test".

## Checklist

- [x] 100 questions written with the business question designer, each joining subjects the semantic model relates, insider trades included (2026-12-24 15:41 ET; declared in `arks/finance/destination/ontology/questions.finance.yaml`)
- [x] Every answer query run as the read-only login and returning rows (2026-12-24 15:41 ET; 214 declared, grader contract tests passed)
- [x] Review findings fixed: wrong keys, keys against the answering rules, ambiguous wordings and database-specific syntax (2026-12-24 15:57 ET; Spec, Standards and GoF on risky-reviewer; every changed query run and returning rows)
- [x] The 100 asked of AutoOntology and graded (2026-12-24 17:51 ET; Sonnet 5.6 medium: 84 right and 16 wrong across two runs, before these fixes)
- [x] Keys, question wordings, the grader's rounding of small measures and one answering rule fixed from those misses (2026-12-24 17:51 ET; grader test failed first: `a measure rounded to two places was refused`)
- [ ] The changed questions asked again; data misses counted apart (ticket 34)
- [x] Root cause of each other miss found (2026-12-24 17:51 ET; from the saved answers and queries)
- [x] Review of these fixes, by the Sonnet reviewer for Standards and Spec (2026-12-24 17:54 ET; a public-repository defect in the test fixed; the four firm rankings and two monthly counts compare figures, not names or months)
- [x] Grader: two figures in each other's place are wrong, and many tied rows no longer take minutes (2026-12-24 18:02 ET; both tests failed first; labels restored in three keys)
- [ ] Learning → skill
