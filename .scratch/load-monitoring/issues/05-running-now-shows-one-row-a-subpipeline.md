# 05: Running now shows one row for each subpipeline

Status: resolved
Type: task
Owner: claude (operator, 2026-12-17: "still grafana is wrong")

## Problem and root cause

After the tile fix, the Running now table listed one row for each reading of the running subpipeline (attempt in one row,
workers in the next, nine rows for one subpipeline), and Why was empty. Its queries carry different labels (`store` on rows a
minute, `cause` on the cause series), and Grafana's `merge` joins frames only when their labels agree, so no row combined.
Read on the live board with the browse skill: nine rows, one value each.

## Checklist

- [x] Test first: `test_running_now_joins_its_readings_into_one_row_a_subpipeline` failed on the old table (`KeyError: 'byField'`: its transformation was `merge` with no options), `test_running_now_shows_why_once_as_the_cause_text` failed (`KeyError: 'cause'`: the cause label was never renamed), both pass after (2026-12-17 21:28 ET)
- [x] The table joins its readings on the subpipeline, keeps the first Lane and where, shows Why once as the cause text (`dashboard.py`) (2026-12-17 21:28 ET)
- [x] Read live after `monitoring.py up --run local-20261217`: one row for company-facts-part-1, headers Subpipeline, Lane, where, Attempt, Workers, Elapsed min, Bound min, Log age min, CPU %, Memory MB, store, Rows/min, Why (2026-12-17 21:28 ET)
- [x] The skill says a table of several queries is checked for one row a subpipeline (`load-monitoring/SKILL.md`, "Check the board by eye") (2026-12-17 21:28 ET)
- [x] Review: the Why test also asserts the cause series' numeric column is hidden; with the exclusion removed it failed (`KeyError: 'Value #I'`), with it passes (2026-12-17 21:32 ET)
- [x] Learning → skill: `load-monitoring/SKILL.md`, "Check the board by eye" (2026-12-17 21:28 ET)
