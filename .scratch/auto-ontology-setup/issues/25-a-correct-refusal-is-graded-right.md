# A correct refusal is graded right, and a place counts every row

Status: open

Operator, 2026-12-24: "so correct refusal should be marked as correct". A run on Claude Sonnet 5.6 refused two questions the
data cannot answer, in words the questions did not list, and dropped unnamed companies before working out places.

- [x] A refusal that says the data lacks what was asked is right in any of the usual wordings; the model-failure reply still is not (`test_a_decline_may_say_in_any_of_the_usual_ways_that_the_data_lacks_it`, failed first: `'no answer' == 'right'`) (2026-12-24 14:50 ET)
- [ ] Rule: a place in a ranking is worked out over every row with the figure; names filter only what is listed (checked by the next graded run)
- [x] Learning → skill: auto-ontology-product-query, the grading of a refusal (2026-12-24 14:50 ET)
- [x] The answer key for funds by country counts a fund once, at its latest filing: 5 funds are filed under two countries, measured on the hosted store (2026-12-24 15:03 ET)
