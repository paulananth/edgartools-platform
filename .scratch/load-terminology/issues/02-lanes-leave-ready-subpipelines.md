# Lanes leave ready subpipelines untaken; the store count disagrees with the sessions

Status: open

Handed to Codex (operator, 2026-12-04). Run aws-20261204-lanes was stopped by the operator at 17:35 ET as ABORTED because most lanes sat idle.

## Evidence (measured on the run, not estimated)

- At 17:33 ET the exporter showed 1 subpipeline progressing (lane 1) and 35 waiting, of which 35 had no waits_for and lane "-". The hosted store showed 0 of 8 workers in use.
- Lanes 2 to 8 had finished their subpipelines within seconds (0 documents loaded, already loaded), so they were free.
- The run log for the last 10 minutes has no "taken by lane", "waits for" or "paused" line for those 35.
- Earlier, admit() logged "waits for the store: it takes 0 more workers, 1 needed" while the store showed 0 of 8 in use.

## Where to look

- skills/data-operations/scripts/load_jobs.py: take() (about line 1749), lane_share(), run_lane(), admit() (about line 364), store_left() and workers_in_use() (about lines 481 and 460).
- store_left counts workers from the process listing (process_listing), not from the sessions the store reports.
- Check the paused_lanes and drain limits read by take() against the state file of a live run.

## Parts

- [x] Exercise 35 ready subpipelines with no waits and 7 free lanes. The scheduler assigned seven distinct subpipelines on the existing code. The hosted keeper log also records all eight lanes claiming more work. See [lane scheduling evidence](02-lane-scheduling-evidence.md) (2026-12-04 18:36 ET).
- [x] Reproduce the store count with 0 sessions and a stated limit of 8. A disposable PostgreSQL 16 proof measured 0 headroom after one empty reading and 8 after two (2026-12-04 18:36 ET).
- [x] Fix the reproduced visibility defect. The exporter test went from emitting zero occupancy rows to reporting both claimed and running lanes (2026-12-04 18:36 ET).
- [x] Verify two concurrent lane workers, exporter output, and store admission with disposable PostgreSQL 16. The proof used tagged test writes in place of document processing (2026-12-04 18:36 ET).
- [ ] Match a future hosted admission wait to its worker charges and session measurements at the same timestamp.
- [ ] Dashboard: the Lanes in use now panel (skills/load-monitoring/scripts/dashboard.py) is on a separate PR; check it shows every busy lane on the next run.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md` documents admission and periodic worker counts. `skills/load-monitoring/SKILL.md` documents lane occupancy (2026-12-04 18:36 ET).
