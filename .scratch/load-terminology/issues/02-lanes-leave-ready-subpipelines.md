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

- [ ] Reproduce in a unit test first: 35 ready subpipelines with no waits and 7 free lanes; take() must hand one to each free lane. The test must fail before the fix, and the assertion must say what it failed on.
- [ ] Reproduce the store count: workers_in_use() versus the sessions the store reports, for a load with 0 sessions and a stated store limit.
- [ ] Fix the cause the failing test shows. Keep the lane rule: any free lane takes the next ready subpipeline; waits_for is the only order.
- [ ] Run a real case on a disposable local store with more than one lane and check the lanes that took work.
- [ ] Dashboard: the Lanes in use now panel (skills/load-monitoring/scripts/dashboard.py) is on a separate PR; check it shows every busy lane on the next run.
- [ ] Learning → skill: data-operations HOSTED-LOADS.md, the lane bullets.
