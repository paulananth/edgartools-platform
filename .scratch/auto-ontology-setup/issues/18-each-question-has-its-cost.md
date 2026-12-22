# Each question has its cost

Status: resolved

The operator asked "how do we cost each question", then "yes build the question cost report" (2026-12-21). AutoOntology has no
observability layer (no tracing, no token or model counts); it keeps one row a question with its ask and answer times. The model
gateway keeps one line a model call with no question named. Joined on time, each question gets the calls its window alone holds.

## Parts

- [x] `question_cost.py` in the model-gateway skill: reads AutoOntology's question log read-only and the gateway's lines; a question gets the attempts only its window holds, an attempt in two windows is shared and counted apart, a question asked before the gateway's first kept call is counted, not costed (tests/contracts/test_question_cost.py, 4 tests) (2026-12-21 19:57 ET)
- [x] Proved on the live data: the two clocks agree to 0.02 s; 247 questions answered since the gateway kept calls, 5 asked alone with a median of $0.0024 at API price (the day's average by the window method, $0.0026); 147 attempts in no question all fall in hours with no question (the app's other work) (2026-12-21 19:57 ET)
- [x] Learning → skill: model-gateway "Answer a model usage question", what each question cost and why questions asked side by side show only their own calls (2026-12-21 19:57 ET)
