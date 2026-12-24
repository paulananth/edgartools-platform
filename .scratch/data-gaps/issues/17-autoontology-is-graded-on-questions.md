# AutoOntology is graded on declared questions

Type: task
Status: open
Kind: query layer
Blocked by: none

AutoOntology answered hard multi-join and time questions right, and still gave wrong answers with no warning where the data was partial
or a view's instructions were silent. Each question it must answer is declared with the SQL whose rows are right, so a change to the
semantic views is measured before and after.

Graded on the hosted store, 2026-12-21: 16 of 20 right before the view changes. The four: two declines that ran an empty query (the grader's
fault), the top private-fund advisers ranked from one month's publication, and an insider-sale question that did not say whether option
sales count.

## Checklist

- [x] Declared questions with their answer SQL, subject picked from the store, and the words a partial answer must say (2026-12-21 10:29 ET)
- [x] `ask_questions.py` grades a running AutoOntology: right, wrong, silent on coverage, no answer; `tests/contracts/test_autoontology_is_graded_on_questions.py` (2026-12-21 10:29 ET)
- [x] An answer with no query is no answer, not wrong: a ChatGPT usage limit made 12 answers "wrong" in one run. `test_a_question_with_rows_given_no_query_is_no_answer_not_wrong` failed first (`'wrong' == 'no answer'`) (2026-12-21 10:29 ET)
- [x] A decline is right when it gives no value and says why. `test_a_decline_may_run_a_query_that_gives_no_value[rows1]` failed first (`'wrong' == 'right'`) (2026-12-21 10:29 ET)
- [x] The views' instructions say how a fiscal year is keyed, what the 13F and insider data lack, and that a private-fund ranking takes each adviser's own latest month; worked queries run on the store (2026-12-21 10:29 ET)
- [x] Any question can be put to AutoOntology from the command line (`ask_questions.py --ask`), and the rule to ask it first is in CLAUDE.md and the skill (operator, 2026-12-21: "use auto ontology for any question answering make it a rule"): asked two questions of the running AutoOntology, and `test_a_question_of_ones_own_gives_the_words_the_query_and_the_rows` (2026-12-21 11:15 ET)
- [x] The grader takes no near miss (Tessl on #2906): a count is exact, rows match in any order, a boast is no admission, a cut-off answer is that question's alone; failed first: `test_an_answer_is_right_when_each_expected_row_is_one_of_its_own` with a count one too many (`assert 'right' == 'wrong'`) and with near rows in the other order (`assert 'wrong' == 'right'`); `test_an_invented_figure_or_a_claim_of_full_coverage_is_never_right` on each boast (2026-12-21 11:15 ET)
- [x] An answer printed by `--ask` shows no CUSIP, alone or inside an ISIN (Tessl on #2908): `test_an_answer_shows_no_cusip` failed first (`assert "ZZZZZZ10" not in shown`) (2026-12-21 11:45 ET)
- [x] The grade follows the data, not the model (Tessl on #2908): a usage-limit message is no refusal, a currency name is no figure, "not all" admits a gap, a whole amount may be rounded. `test_a_decline_gives_the_datas_reason_and_no_figure`, `test_an_answer_that_says_not_all_filings_are_held_admits_the_gap` and `test_an_amount_may_be_rounded_and_a_count_may_not` failed first (2026-12-21 11:45 ET)
- [x] The questions rebuilt for complexity and value, none about data quality (operator, 2026-12-21: "it cannot be a data quality question must have a wow factor") (2026-12-21 12:30 ET): 14 questions: ten company-fundamentals comparisons across years (profit concentration, capex growth, loss to profit, payouts above free cash flow with rising debt, interest not covered, revenue-rank climbers, steady five-year growers, revenue up with profit down, gross margin gains), fund net new money, the largest private-fund advisers, 2021 offerings that lost money in 2025, and two refusals. Every reference query ran on the hosted store in about a second; the question whose top answers came from a revenue fault was dropped. Insider questions wait for the insider backfill
- [x] 100 more business questions, 114 in all, and each miss traced to its cause (operator, 2026-12-22: "add 100 more business question if the answer is wrong find the root cause and fix it"): 74 right on luna, 79 after the first round of rules (2026-12-22 08:21 ET)
- [x] The main cause: AutoOntology shows a worked query's description cut to 160 characters, so a domain's instructions never reached a question. They are in the organization instruction, which arrives whole; `test_each_domains_instructions_reach_every_question_whole` failed first (`AttributeError`: no `rules_of`) (2026-12-22 08:21 ET)
- [x] The organization instruction is a numbered list, 1, 1.1, 1.1.1, numbered by the script (operator, 2026-12-22: "Maintain the organization instructions in token efficient markdown with numbering"): `test_each_domains_instructions_reach_every_question_whole` (2026-12-22 08:21 ET)
- [x] A day given with midnight is that day; the new cases of `test_an_answer_is_right_when_each_expected_row_is_one_of_its_own` failed first (`'wrong' == 'right'`) (2026-12-22 08:21 ET)
- [x] All 114 graded on luna with whole rules: 94 right (run saved 2026-12-22 08:24 ET). Its 20 misses by cause: an answer key or a question with two readings, a refusal the grader did not know, a rule not stated, and a stated rule not kept (2026-12-22 09:30 ET)
- [x] The causes fixed where they live: six answer keys order filing dates as dates, two keys count what the question asks, four questions say one thing, and the rules name the report for a date, the join, the filing quarter's column and "for the first time" (2026-12-22 09:30 ET)
- [x] A refusal typed with a curly apostrophe is a refusal: `test_a_word_typed_with_a_curly_apostrophe_is_the_same_word` failed first (`'no answer' == 'right'`) (2026-12-22 09:30 ET)
- [x] `--missed <run>` asks only what a run did not get right: `test_the_questions_a_run_missed_are_those_not_right_in_it_and_those_worded_since` failed first (no attribute `missed`) (2026-12-22 09:30 ET)
- [x] The 20 misses on sol, after those fixes: 18 right. Its two misses came from rules that named one table or left out the holdings; both rules corrected (2026-12-22 09:30 ET)
- [x] A model switch says the running gateway must start again: sol's first 15 calls were refused as an unknown model; `test_a_model_written_while_the_gateway_runs_says_the_gateway_must_start_again` failed first (no `RESTART:`) (2026-12-22 09:30 ET)
- [x] Reviewed on three axes (risky-reviewer): GoF leave it; Standards five and Spec eleven findings. Fixed: a 13F filing of several managers is summed once and counts each manager; a private fund of several types, a superseded fund report, an adviser of merged masters; an unnamed master is in no ranking; rules that contradicted a key or each other, a database's own date function, an example that was an answer's filter, repeated rules, a lender's figure in ticket 19. Left: two plain one-line rules are refused by name, since a declared rule is a list line (2026-12-22 09:38 ET)
- [ ] All 114 graded again on luna with the corrected rules, keys and rebuilt figures, then its misses on sol; both counts here
- [ ] Insider-trading questions, once the insider filings before August 2026 are loaded
- [ ] A corporate-family view, with its two questions: a current parent link has no valid_to (AutoOntology counted 135,840 with ended links, the store 135,833). It reads `silver.relationship`, which is not Certified: it waits for the operator's word on certifying that table
- [ ] The views applied to AutoOntology (`semantic_views.py apply`), then graded again; both counts here
- [x] Learning → skill: auto-ontology-product-query, "Grade it on declared questions" (2026-12-21 10:29 ET)
- [x] A data quality question quotes its column, so a column called `row` is not asked as "no row"; 15 of 300 probe answers had missed for that wording. `test_probe_and_physical_design_audit.py` failed first (`KeyError` on the quoted question) (2026-12-23 07:42 ET)
- [x] Learning → skill: auto-ontology-product-query, a probe question quotes its column name (2026-12-23 07:42 ET)
- [x] A probe's `empty` key counts empty text in a text column: 11 of 300 right answers had been marked wrong, all on code lists' `definition`; `test_probe_and_physical_design_audit.py` failed first (`assert 1 == 2`) (2026-12-23 09:12 ET)
- [x] Learning → skill: auto-ontology-product-query, empty text is empty (2026-12-23 09:12 ET)
- [x] Learning → skill: auto-ontology-product-query "Grade it on declared questions" and "Keep a run fair"; semantic-views "Declare a domain"; auto-ontology "Lessons"; data-modeling GOLD, the master views; model-gateway `init` (2026-12-23 14:38 ET)
- [x] A fund is named by its series's master and an adviser by its filing's; every ranking example keeps named rows only, takes
  each fund's latest report and gives a filing of several managers to its lowest cik, as the answer keys do (contract
  tests, 2026-12-23 14:38 ET)

## Accuracy to 99% (operator, 2026-12-24: "run auto ontology questions find issues fix the root cause repeat until we get 99% accuracy")

At least 113 of 114 right in one full run.

- [x] The master views on the hosted store, with each dimension's attributes, and AutoOntology reads them in place of the MDM tables: views replaced and reader grants read back; the graded runs' queries read `master` (2026-12-24 12:21 ET)
- [ ] The general business rules the misses showed
- [ ] Answer keys on the master views; three keys' sign and unfiled parts fixed
- [ ] All 114 graded; misses traced and fixed until 113 or more are right
- [x] AutoOntology no longer counts the rows of each candidate table before writing a query: the running container reads the setting as off; one revenue question took 60 s before and 24 to 55 s after (2026-12-24 11:21 ET)
- [x] A master view joins a source key in the master's own key type: `test_a_source_key_reaches_its_master_by_the_masters_own_key` failed on the old views (the plan cast `filed.entity_id` to text) and passes; views replaced on the hosted store, reader grants read back (2026-12-24 11:21 ET)
- [x] The affected tests pass: 261 contract tests and 19 database tests (2026-12-24 11:21 ET)
- [x] All 114 graded on gpt-6-luna: 88 right. The 26 misses asked again on luna: 12 right, 14 missed twice. Those 14 with gpt-6.2-sol answering: 13 right. Sol's one miss is a wrong answer key: it counts holders per CUSIP, not per security (4,941 and 4,951 managers, counted on the store). Three runs, never one score (2026-12-24, answer files 103925, 113755, 114930) (2026-12-24 12:16 ET)
- [x] Every question worded in business terms, no table or column name (operator, 2026-12-24: "question cannot be using table and column names it has to be a business question"); the graded runs above are on this wording (2026-12-24 12:21 ET)
- [x] A run's questions and answers show on the dashboard while it runs: `test_a_run_in_progress_shows_the_answered_questions_and_those_still_waiting` (2026-12-24 12:21 ET)
- [x] Review (Standards, Spec, GoF) and PR 3008: GoF leave it; four Standards findings and Spec's link and records fixed; Spec's answer-key findings (holders per CUSIP, a shared filing credited to each manager, amended reports repeated) go in the next change (2026-12-24 12:21 ET)
- [ ] ~~All questions revised with the business question designer skill (operator, 2026-12-24: "after this revise all questions using business question designer")~~ deferred to data-gaps 28: it changes what is asked, so its score is not comparable with these
- [x] Each of the 26 misses of the luna run traced from its saved query and rows. Main cause of each: rule unclear, incomplete or misleading 10; rule missing 5; clear rule ignored 4; question wording 2; answer key or accepted wording 2; not proven 3 (no query returned, or a slip right on the next try) (2026-12-24 12:47 ET)
- [x] Answer keys count a security once, however many CUSIPs it has, credit a shared filing to one manager and take one report per fund: seven keys compared old against new on the store, one value changed (holders of one security, 4,941 to 4,951) (2026-12-24 12:47 ET)
- [x] A refusal saying "does not contain" is a refusal: `test_a_decline_gives_the_datas_reason_and_no_figure` failed first (`'no answer' == 'right'`) on both declining questions (2026-12-24 12:47 ET)
- [x] Every declared rule can be numbered for AutoOntology: `test_every_declared_rule_can_be_numbered_for_autoontology` failed first (`SystemExit: ... is no rule of the list`) on a line nested too deep (2026-12-24 12:47 ET)
- [x] The general rules sharpened and applied to AutoOntology; read back with no instruction missing (2026-12-24 12:47 ET)
- [x] Golden records with no name found while tracing, ticketed as data-gaps 29 (2026-12-24 12:47 ET)
- [x] The 26 misses asked again on gpt-6-luna with the sharpened rules and corrected keys: 20 right, against 12 before. A check of the fixes, not a score. Of the six left: two rules clear and ignored, two questions worded to allow the wrong reading, one rule of mine that collided (net flow's sign, reworded), and two causes of their own ticketed: CUSIPs readable (data-gaps 30), slow security names (data-gaps 31) (2026-12-24 12:47 ET)
- [x] Full run of the 114 on gpt-6-luna with rules before the reviews' rewording: 98 right, against 88. Not the score, since rules changed after. Of the 16 misses, a rule of ours caused four: "rank by the thing's own key" was read as ordering by the key first (three), and "a positive number" as ABS on filed amounts (one). Both reworded (2026-12-24 13:22 ET)
- [x] Two questions say the shape of the answer they are graded on (calls and puts side by side; one percentage a year), so their scores are not comparable with earlier ones (2026-12-24 13:22 ET)
- [ ] Learning → skill
