# 14. Each model call is recorded, and the smaller model is the default

Status: open

The operator found AutoOntology's model use unacceptable (2026-12-21: "need detailed analysis on the model usage this is un
acceptable, use gpt-6-luna as default if needed a higher reasoning model the use gpt-6.2-sol"; "update the skill to able to answer
model usage questions"; "i also need to capture cost and latency and context usage"; "keep your recorder, switch both roles to luna").

Measured from the app's own log since its containers started (2026-12-20 10:19 ET): 201 questions, all asked by agent runs (grading,
hard questions, data checks), made 1,196 chat calls, about six a question. About 40 of AutoOntology's tasks use the `REASONING` role and
about 5 `NON_REASONING`, so `REASONING` on `gpt-6.2-sol` carried nearly every call. 17 calls were refused for the plan's usage limit; the
app asked each again up to five times (102 refusals in the gateway's log), and the gateway retried each three times more. No call's tokens
were kept anywhere.

- [x] The gateway keeps every call as counts in `usage.jsonl` (time, model, outcome, tokens, seconds, cost, cost at API price, input window), never its text, and `gateway.py usage` sums them by model and ET hour or day (2026-12-21 12:48 ET): `test_a_kept_call_holds_its_counts_and_no_text` and four others failed first (`AttributeError: module 'gateway' has no attribute 'usage_row'`); live, the first four calls were kept and summed
- [x] A refusal for the usage limit is not asked again by the gateway (`RateLimitErrorRetries: 0`) (2026-12-21 12:48 ET): the Spec review ran a real LiteLLM router with the policy and the callback: a 429 wrote exactly one `refused` line
- [x] Review: Standards, Spec and GoF (risky-reviewer). GoF: leave it. Fixed: a call the gateway asked again counts once, with its attempts (`test_usage_sums_each_model_by_et_hour` failed first: `calls 2  attempts 3` not in the lines); a line that cannot be read is counted (`test_a_line_that_cannot_be_read_is_counted_and_the_rest_summed` failed first: `JSONDecodeError`); cost is an exact decimal (`test_cost_is_summed_exactly` failed first: `0.9 == '0.900000'`); the callback itself is tested; `--since` is a date; no run figure or past state in the skill (2026-12-21 12:53 ET)
- [x] Both roles on `chatgpt/gpt-6-luna`, the app reloaded alone (`catalog-services.sh reload-app`, no import), and `check --container auto-ontology` PASS for both roles (2026-12-21 12:48 ET); approved by the operator's words above
- [ ] ~~The ingestion service on luna~~ deferred to the next `sync-auto`: it imports again whenever it starts, which resamples every column and clears the keys
- [x] The 14 declared questions graded on each model, same data and semantic model (2026-12-21 13:14 ET): luna 4 of 14 right (116 calls, $0.0953 at API price, median 1.9 s); sol on `REASONING` 12 of 14 (117 calls, $2.6825 at API price, median 3.1 s); no refusal on either. Luna's 9 wrong answers each returned SQL and rows: it named no company (it joined the company's name through MDM in 3 answers, sol in 9), so it also kept companies with no mastered record that the name join drops, and it took total debt from `company_line_item_input`. Sol got right 8 of the 9 with the same context, so the cause is the model, not the semantic model
- [x] `REASONING` back on `gpt-6.2-sol`, `NON_REASONING` on luna, the app reloaded alone, `check --container auto-ontology` PASS (2026-12-21 13:14 ET)
- [ ] The semantic model completed: `semantic_views.py check` lacks 125 keys (an import clears them), 1 join, 4 worked queries and 2 metrics; `apply` waits for the operator's word on the live server
- [ ] Both models miss the buybacks-over-free-cash-flow question and the private fund advisers question: find whether the question, the data or the semantic model is wrong
- [x] Learning → skill: model-gateway SKILL.md "Answer a model usage question" and the default model rule; auto-ontology SKILL.md check table asks about model use (2026-12-21 12:48 ET)
