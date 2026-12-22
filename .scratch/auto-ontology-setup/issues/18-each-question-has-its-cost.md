# Each question has its cost

Status: resolved

The operator asked "how do we cost each question", then "yes build the question cost report" (2026-12-21). AutoOntology has no
observability layer (no tracing, no token or model counts); it keeps one row a question with its ask and answer times. The model
gateway keeps one line a model call with no question named. Joined on time, each question gets the calls its window alone holds.

## Parts

- [x] `question_cost.py` in the model-gateway skill: reads AutoOntology's question log read-only and the gateway's lines; a question gets the attempts only its window holds, an attempt in two windows is shared and counted apart, a question asked before the gateway's first kept call is counted, not costed (tests/contracts/test_question_cost.py, 4 tests) (2026-12-21 19:57 ET)
- [x] Proved on the live data: the two clocks agree to 0.02 s; 247 questions answered since the gateway kept calls, 5 asked alone with a median of $0.0024 at API price (the day's average by the window method, $0.0026); 147 attempts in no question all fall in hours with no question (the app's other work) (2026-12-21 19:57 ET)
- [x] Review findings fixed (Spec): a call is owned whole by its trace; an unanswered question and one asked the day before still hold their windows; a partly priced question and one with no call kept have no price. Failing first, each on its assertion: test_a_call_is_owned_whole_by_its_trace `(1, 1, 1) == (1, 2, 0)`, test_an_unanswered_question_still_shares_the_calls_in_its_window `(2, 0) == (0, 2)`, test_a_question_running_over_the_first_day_holds_its_calls_and_is_not_reported `['alpha', 'beta'] == ['beta']`, test_a_partly_priced_question_has_no_price, test_a_question_with_no_call_kept_is_counted_not_costed_at_nothing, test_a_time_with_no_zone_is_refused (no ValueError raised). GoF: the gateway's lines are read by one `gateway.read_usage` for `usage` and the report; the live figures are unchanged (2026-12-21 19:59 ET)
- [x] Learning → skill: model-gateway "Answer a model usage question", what each question cost and why questions asked side by side show only their own calls (2026-12-21 19:57 ET)
