# One definition per fact for the question service, graded to 99%

Status: open

A query reached a fund's or company's master through the identifier list. The operator: "you should be using id to
reference the master data"; the chosen way is the ids as columns of the reader's views, looked up when the view is
read, so no master id is stored on a silver row.

The operator then ruled "one fact cannot have two copies": the views that carried the ids repeated their tables and are
removed, so a query reaches a master through the identifier list. The parts struck through below are withdrawn by that
ruling.

The graded run on gpt-6-luna scored 208 of 214 (2026-12-25) before this change.

## Parts

- [ ] ~~`latest` views carry their master ids; a private fund view, one row per fund, fund type and month (tests in
  `test_autoontology_reader.py`, 12 passed) (2026-12-25 08:59 ET)~~ withdrawn: one fact, one copy
- [ ] ~~Rules point at them, with one line each for three other misses of that run (2026-12-25 08:59 ET)~~ withdrawn: one fact, one copy
- [x] Contradictions removed from the rules, one metric and two worked queries (the registrant query listed 20 rows
  for 12 registrants), long rules shortened; contract tests 1049 passed (2026-12-25 09:26 ET)
- [x] The writing rule for token-efficient, non-contradicting instructions is in the semantic-views skill (2026-12-25 09:26 ET)
- [ ] ~~The views on the hosted store, imported by AutoOntology, rules applied and confirmed by export (2026-12-25 09:51 ET)~~ withdrawn: one fact, one copy
- [x] The registered fund, private fund and missed questions asked again: 39 of 47; five that the 208 run had right
  were wrong (2026-12-25 09:51 ET)
- [x] Causes fixed: a latest view's columns take their tables' definitions; the private fund view keeps one row per
  fund type and a yes spelled 'Yes'; a holding's percentage and the two `position` columns say what they are; rules
  for counting yearly-report funds, detail tables and owner joins (failed first: `test_a_latest_view_takes_the_definitions_of_the_tables_it_shows`, `overlay` took no views;
  `test_the_latest_view_orders_filing_numbers_as_numbers_and_names_the_master_by_id`, it showed `No` where a filing said `Yes`) (2026-12-25 09:51 ET)
- [ ] ~~Specs registered, readers reprovisioned, feed and rules applied, confirmed by export~~ withdrawn: one fact, one copy
- [x] A run stops at its first miss: `--stop-at-wrong` (test_a_run_told_to_stop_asks_nothing_after_the_first_miss, failed first: TypeError, unexpected keyword) (2026-12-25 11:17 ET)
- [x] Median securities counted from the matched-holdings view (102 for 100, measured both ways): rule names the trap; apply and ask again; asked again, right (2026-12-25 14:32 ET)
- [x] A fact in one place only (operator: "one fact cannot have two copies"): the latest fund views removed, "one row per fund" is a definition (test_the_declared_context_holds_each_fact_and_rule_once, failed first: the two views repeat their tables) (2026-12-25 11:17 ET)
- [x] The context-building rules live in the `context-audit` skill; semantic-views and answer-accuracy link to it (2026-12-25 11:17 ET)
- [x] Hosted: readers reprovisioned (drops the views), AutoOntology holds them no more, rules applied (verifier: 0 left over) (2026-12-25 14:32 ET)
- [x] Questions tested for value; 30 with none cut, 214 to 184 (operator: "still have 150 - 200 questions"); questions audited as ark context (test_a_question_declared_twice_is_found, failed first: TypeError) (2026-12-25 11:21 ET)
- [x] True data only, a rule every task reads (CLAUDE.md, operator's words) (2026-12-25 11:28 ET)
- [x] The service's instructions say it too: no figure or name the query did not return (applied) (2026-12-25 11:47 ET)
- [x] First full run of the 184 stopped at its first miss (91 right): one row per series_id merged funds with none; the fund-holdings rule is limited to its table and the yearly-report rule names the trap (2026-12-25 11:47 ET)
- [x] Second run stopped at question 1: a filter on basis, a note, dropped companies; the rule says never filter on it, grain measured (0 repeats) (2026-12-25 11:50 ET)
- [x] Third run stopped after 138 right: private funds counted for "yearly reports" (2 questions), and two rows where one line was asked; both defined (2026-12-25 12:24 ET)
- [x] Context audit, one definition and no typed values: code lists read from the store (one typed list was wrong, one stale); bare terms qualified; test_a_term_defined_twice_is_found_and_a_qualified_one_is_not and test_a_rule_that_names_a_code_column... failed first (2026-12-25 13:26 ET)
- [x] A refusal saying data "is not held" graded right (failed first: 'no answer' == 'right') (2026-12-25 13:26 ET)
- [x] A question about a period still to come was once answered from the catalog's descriptions; the rule now says the whole answer (2026-12-25 13:34 ET)
- [x] A run stopped after 62 right: margins rounded to two decimals in the query; the query now returns figures as computed (2026-12-25 13:52 ET); replaced by the one rounding below
- [x] One rounding for every figure (operator: "2 for amount 4 or 6 for %"): amount 2, percent 4, fraction 6 (2026-12-25 13:59 ET)
- [x] Three reviews of PR 3031 (risky-reviewer): a rule naming two removed columns, a dead copy check, a lost docstring, typed lists, overlong lines, a stale skill line, one rule shaped on a question: fixed (2026-12-25 14:32 ET)
- [x] "Monthly average" and "daily average" take that column alone: two rules had collided in a run (2026-12-25 14:32 ET)
- [x] A run asks first what earlier runs missed (operator: "start from failed question"); test_questions_missed_before_are_asked_first_and_kept_in_their_place failed first: no attribute missed_before (2026-12-25 14:32 ET)
- [x] A run stopped after 7: companies with no buybacks were dropped; the rule gives the one-sum form; asked three times, right twice, a rule not always followed (2026-12-25 14:49 ET)
- [x] A run stops at the miss that loses 99%, the second of 184 (operator: "Yes"); test_a_run_allowed_one_miss_stops_at_the_second failed first: TypeError (2026-12-25 14:58 ET)
- [x] Metrics for figures missed more often than the run (paid to shareholders 11 of 41 asks, free cash flow 15 of 71, net money into funds 6 of 67), and the rules behind four misses tightened; skills say when a metric helps (2026-12-25 16:01 ET)
- [x] A metric for every calculated figure (36 more; operator: "add metrics for all"), validated by the context audit, which now checks metrics; test_a_metric_named_twice..., test_a_rule_that_repeats... and test_a_metric_that_names_a_value... failed first; the audit found the fund count formula also written in two rules (2026-12-25 16:01 ET)
- [x] Every metric says how it adds up (additive, semi-additive, non-additive; operator: "is there any non-additive / semi-additive metrics audit"), checked by the context audit; test_a_ratio_or_median... and test_a_metric_that_does_not_say_how_it_adds_up... failed first (2026-12-25 16:01 ET)
- [x] The service held 55 definitions its compile cut from our queries, competing with the metrics; apply removes them; test_definitions_the_service_cut_from_our_queries... failed first: no attribute mined (2026-12-25 16:07 ET)
- [x] A full run missed two: the concentration rule matched "the 50 largest" funds, and a top ten's share dropped unnamed rows; both rules limited, context audit says to search the questions for a rule's words (2026-12-25 16:31 ET)
- [x] Positions with no percentage sorted as the largest: 13 of 13 right answers skipped them, 6 of 8 wrong did not; the ranking rule says so (2026-12-25 16:44 ET)
- [x] Two more misses: empty measures counted as having the ratio (both rules on empty figures merged into one); the debt of a named year taken as the largest of three (rule moved under "Every year") (2026-12-25 17:01 ET)
- [x] Screen of 33 questions missed today, three asks each: 5 of 99 not right on 4 questions (blank yes/no flags dropped, an amended report counting a fund twice, state and country as two places, one adviser per fund); four rules fixed (2026-12-25 17:27 ET)
- [ ] Ask the missed questions and the metric questions five times each on the final context, then one full run
- [ ] Rewrite the 41 that only describe a crowd and add a time comparison where the data allows (of 66), each expected answer run on the store
- [ ] Six moonshot questions as a stretch set, outside the 99% count: answerability checked
- [ ] The same questions asked twice, then one full run
- [ ] ~~A join on `series_id` AutoOntology inferred on the latest fund view~~ gone with that view
- [ ] ~~A fund series master with no name hides a large fund from a ranking~~ deferred to 29: a data fault, counted apart
- [x] Before any grading: the four "Which ten" custodian, adviser, audit firm and prime broker questions expect each firm's name, its master's where its number has one, else the spelling filed most often, and the service is told the same; ten rows each on the hosted store, no empty name (`ask_questions.py --expected`) (2026-12-25 22:25 ET)
- [x] Before any grading: the two declined questions no longer pass on "available data" or a broken-service message (`test_no_declared_question_that_declines_passes_an_invented_name_or_a_failed_answer`, both cases failed first as `right`) (2026-12-25 21:32 ET)
- [ ] A decline that also names an invented answer in words, with no figure or row, still passes (review of #3045): the grader reads no names
- [x] Before any grading: the expected queries over yearly reports rank funds as the rule says (`RANK()`, filing date as a date); the seven rewritten queries gave the same rows before and after on the hosted store (2026-12-25 22:25 ET)
- [x] Before any grading: the securities-on-loan share divides by the daily average for money market funds and the monthly one for others, as the definition "average net assets" says; ten rows on the hosted store (2026-12-25 22:25 ET)
- [x] The grader failed an answer only on its values: an empty figure that swaps places, and a different column supplying the match on each row, now fail (`test_an_answer_is_right_when_each_expected_row_is_one_of_its_own`, two cases failed first as `right`) (2026-12-25 21:29 ET)
- [ ] The grader passes a reversed ranking (a question declares no order), an unrelated column in a one-row answer, and fewer decimals than the rounding rule (it cannot tell an amount from a fraction)
- [ ] A column empty in every expected row is ordered as a figure, so an answer that moves an always-empty name fails (review of #3044)
- [x] Cash left after debt and free cash flow count only companies that filed both sides when added across companies, stated in both metric descriptions; `test_semantic_views.py` passed (2026-12-25 22:25 ET)
- [x] The full run of 2026-12-26 stopped at two misses (10 right, 172 not asked), both fixed, each asked five times after: the payout question (a sum of parts must not need every part because the other side of its comparison does), and the 2040 question (a rule that said run no query left the model unsure the year was still to come; it may now query). The grader also refused two right refusals (`does not hold`, `is in the future`): `test_a_decline_may_say_in_any_of_the_usual_ways_that_the_data_lacks_it` failed first on both (the verdict was `no answer`, not `right`), 86 pass (2026-12-26 07:23 ET)
- [x] Grading reset (operator, 2026-12-26: "reset the approach for grading"): each full run asks every question, then the misses are grouped by cause; `answer-accuracy` says so (2026-12-26 08:03 ET)
- [ ] Two causes from the second run of 2026-12-26, sharpened in place: a thing "known by" a number shows its name; ETF or not is the flag alone
- [ ] 30 funds have an ETF detail row and an empty ETF flag (hosted store, 2026-12-26, latest yearly report filed January to March 2026): the source's own, or ours
- [x] Baseline: one full run of 184 questions, no stop at a miss, 179 right, 5 wrong, none unanswered (gpt-6-luna, high effort,
  branch `claude/names-and-kinds`, 2026-12-26 08:03 ET run). Causes (2026-12-26 08:44 ET):
  - a second figure narrows who is counted, 2: a share of all companies' capital expenditure joined revenue and dropped companies
    without it (a stated rule not followed); negative book value took US dollars from revenue, a rule meant for ratios alone
  - two rules collide, 1: "a ranking filters to a master's name" dropped prime brokers with no golden record, against "else the
    name filed" (data-gaps 42)
  - a stated rule not followed, 1: custodians shown by legal entity identifier; the question says they are "known by" it
  - grader or question, 1: gross margins given as percents, the expected fractions; the values are the same
- [ ] Fix the causes together, then one full run again
  Fix with them (review of this branch): "counted by a number: show the name" and "for a count, join the master only to group by
  one of its fields" disagree on a count asked by a number. The rules stay as measured until then.
- [ ] `Learning → skill`: context-audit (one copy, one definition, no typed value), answer-accuracy (stop at the first miss), business-question-designer (is it worth asking)
