# A dashboard of the question runs

Status: resolved

The operator asked for "a dashboard to view the question and results of auto ontology questions run", then "graded runs only, build it"
(2026-12-22). Questions asked outside a graded run are left out: they have no right answer to compare with, and AutoOntology's own
Analytics page lists them.

## Parts

- [x] `question_dashboard.py` makes one private page from every graded run in a folder: verdicts by run, filters, expected rows beside AutoOntology's, query, times and cost; identifiers Gold masks are masked (tests/contracts/test_question_dashboard.py, 4 tests) (2026-12-22 07:03 ET)
- [x] A graded run of the declared questions is a dated file, as a probe run is: each run wrote over `answers.json`, the one before was lost (2026-12-22 07:03 ET)
- [x] `question_cost.costed` gives the report to the page and to the command line (2026-12-22 07:03 ET)
- [x] Proved on the 7 runs kept on this machine (268 questions): opened in a browser, light, dark and at phone width, with no console error (2026-12-22 07:03 ET)
- [x] Review findings fixed (Standards and Spec, risky-reviewer; GoF: leave it). Failing first: test_a_question_does_not_take_the_cost_of_the_run_before (`"cost" not in` failed: a question took the run before's cost), and test_no_place_in_a_row_shows_a_cusip on an identifier straight after a digit and a comma or a point (it was shown) (2026-12-22 07:03 ET)
- [x] The operator: "need the answers as well business question only" (2026-12-22): the page holds the declared business questions only, each with its answer's words and rows under it, and opens on the latest run; probe runs are left out and named (2026-12-22 07:06 ET)
- [x] Learning → skill: auto-ontology-product-query "See the runs" (2026-12-22 07:03 ET)
