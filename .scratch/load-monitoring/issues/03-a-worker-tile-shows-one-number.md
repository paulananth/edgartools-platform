# 03: A tile of the load monitor shows one number

Status: resolved
Type: task
Owner: claude (operator, 2026-12-17: "fix the grafana tooltips", "also update the skill for showing the monitoring")

## Problem and root cause

The Workers running and Worker limit tiles each showed two numbers with no name. Their queries read a raw series, and the
six-hour range holds an older series beside the current one (the `limit` label changed; `vector(0)` has no labels), so each
series became a value. Measured on the live board: `0 0` and `14 8`; Prometheus held one current `load_worker_budget`.

## Checklist

- [x] Test first: `test_a_tile_reads_one_series_so_it_shows_one_number` failed listing Lock waiters, Memory free, Workers running and Worker limit (their queries were not added up), passes after (2026-12-17 20:44 ET)
- [x] The four tiles add their series up (`dashboard.py`) (2026-12-17 20:44 ET)
- [x] The skill says how to check the board by eye (`load-monitoring/SKILL.md`, "Check the board by eye") (2026-12-17 20:44 ET)
- [x] After merge: `monitoring.py up --run local-20261217`, then read the live board: Done 124, Running 1, Failed 0, Workers running 2, Worker limit 14, one number each (2026-12-17 21:28 ET)
- [x] Learning → skill: `load-monitoring/SKILL.md`, "Check the board by eye" (2026-12-17 21:28 ET)
