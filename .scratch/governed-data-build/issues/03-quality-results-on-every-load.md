# Quality results are visible after every load

Type: task
Status: open
Blocked by: none

## What to build

The load runs its checks and the Bookkeeping receipts carry each result. A publish after the load (`rules catalog publish --bookkeeping-run`, run by `load_jobs.py` and `infra/load-pipeline/aws-catalog.sh`) posts them to OpenMetadata. Today every rule there shows no result, and the publish prints "not published" when the catalog is not configured.

## Done when

- The read-back of every load runs the publish, and the proof fails when a registered rule has no result for that load.
- The reason all 68 rules show no result today is found and recorded.
- A failing rule on a dataset is shown in OpenMetadata with its failure action and row count.

## Parts

- [x] Find why the 68 rules in the local OpenMetadata have no result (2026-12-14 15:29 ET): measured on a real load (the N-CEN exchange-traded fund table on a disposable store; run `a1911aa6`, then a forced second run). The load runs its checks (the writer's landing report counts them), but `rules catalog publish --bookkeeping-run <run>` answers "PENDING: No step requested a supported quality receipt" and publishes nothing. Cause: a target at grain `run` (the loader does every step; `bezalel/bookkeeping/clean/config.py` `staged`) keeps its steps in `loader_steps` and holds no unit in Bookkeeping, and `quality.aggregate` reads only `config["steps"]` and the units' receipts, so a run at grain `run` has no quality evidence to read. Also, `bezalel load` never calls a publish; only `load_jobs.py` does, and only when the catalog address and token are configured.
- [x] Run the publish for one real load on a disposable store and read the results back (2026-12-14 15:29 ET): operator, 2026-12-14: chose "B" (the loader sends the counts itself as the load ends; the other choices were a results file per load and per-step receipts in Bookkeeping). Forced loads of the N-CEN exchange-traded fund table (`sec.ncen.fund`, target `ncen_fund_etf`, 1,116 rows) on a disposable store with the local OpenMetadata configured: the load prints `quality results sent to the catalog: 4`, and a direct read of the server shows 4 of its 90 cases with a result (before: 0 of 68), each `Failed` with its failed and passed rows: 8 and 1,108, 12 and 1,104, 5 and 1,111, 11 and 1,105.
- [x] Name every registered rule of the loaded tables that has no result, in the load's output (2026-12-14 15:32 ET): `quality_publish.publish` returns `missing` and the load prints it; `tests/contracts/test_load_quality_results.py::test_a_rule_with_no_result_is_named_and_the_results_that_exist_are_sent` asserts the missing rule (it failed before the change with an ImportError, the module being new). On the real N-CEN load no rule was missing, so the printed list is proved by the test only.
- [ ] Make the proof fail when a registered rule has no result: the load never fails on it (CLAUDE.md: the catalog describes a load and never decides it), so the read-back that fails is a proof step, not the load. To decide with the operator: a failing `rules catalog check` of a load's results, or the load's exit code.
- [x] Prove the failing case with one rule that fails on planted rows (2026-12-14 15:29 ET): `test_a_rule_that_fails_on_planted_rows_is_a_failed_result_with_its_row_count` plants 4 rows (2 below the minimum) through the writer's own `checks.run` and the landing receipt builder: the result is failed with 2 of 4 rows. The real case above is the same on the real capture.
- [x] Learning → skill (2026-12-14 15:29 ET): `openmetadata/SKILL.md` (before "For Bookkeeping runs"): a load at grain `run` sends its silver counts itself; `--bookkeeping-run` finds nothing for it.
- [x] Send the results of the mastered-record rules on a load (2026-12-14 15:35 ET): the loader reads the merge receipts (`mdm.quality.evidence.v1`) with the same code as the per-unit aggregation (`_mdm_summary`, shared). A real load of `sec.thirteenf.securities` (52 documents, mastering target, disposable store) printed `quality results sent to the catalog: 2`; read from the server, `sec.thirteenf.securities.v2.cusip_check_digit` shows Failed with 1 failed and 5,758 passed rows, and `share_class_one_letter` Failed with 3 failed and 5,756 passed. 6 of the 90 cases have a result now (before the ticket: 0). `tests/contracts/test_load_quality_results.py::test_a_merge_receipt_gives_one_result_for_each_mastered_record_rule_with_its_row_count`; `tests/integration/test_quality_recovery_postgres.py` still passes on the shared code.
