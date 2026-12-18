# A run report says where a load's time went

Status: open
Type: task
Owner: claude (operator, 2026-12-18: "make this a skill and a script if it is not already part of data monitoring")

## Problem and root cause

Asked how long a load takes with nothing to load and where the time goes, the answer was assembled by hand from the worker log, the per-subpipeline logs and Prometheus. `profile_load.py` reads
one Bookkeeping run's steps and the database's statements, and `load-monitoring` shows a live board; neither reports a whole run's time by subpipeline, the lanes' idle time or the wastes' signals.

## Checklist

- [x] `run_report.py` reads a load's state file and reports each subpipeline's seconds, wait, documents, deliveries and seconds a delivery, the longest subpipeline, the idle lane seconds and the wastes' signals; `test_a_load_run_report_says_where_the_time_went` (3 tests) failed first (no module) and passes; read on `local-20261218-all`, it gave 1,133 s wall, 8 lanes, 91% of finished subpipeline seconds loading no new document (2026-12-18 09:34 ET)
- [x] The performance-tuning skill says when and how to read it, and what the report cannot measure (2026-12-18 09:34 ET)
- [ ] Profile one empty delivery (`profile_load.py`) and add what it shows to the skill for the motion waste, when the load has ended
- [x] Learning → skill: `performance-tuning/SKILL.md`, "Read where a run's time went" (2026-12-18 09:34 ET)
