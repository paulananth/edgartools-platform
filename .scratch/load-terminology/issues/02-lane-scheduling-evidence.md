# Verify lane occupancy and store admission during the hosted load

Status: open

Follow-up evidence for ticket 02 in [PR #2422](https://github.com/paulananth/edgartools-platform/pull/2422).

## Evidence

- `aws-20261204-lanes` ran loader commit `204414b8466b1bc7b9e047316d10380bb5e951d1`. The scheduler, load rules, and scheduler tests are identical between that commit and the starting `main` commit `b16626bf1`.
- The CloudWatch keeper stream for the ECS task recorded assignments across all eight lanes from 17:30 through 17:36 ET on 2026-12-04. From 17:33:00 through 17:36:13 ET, each of the eight lanes took a new subpipeline at the same logged second its previous subpipeline completed. These records contradict the reported gap in assignments.
- Five subpipelines reported waiting for store workers at 16:56:07 ET. The retained Prometheus sample at 16:56:37 ET showed one active or idle-in-transaction session and 13 workers declared by visible load processes. The next periodic store log showed 0 of 8 at 17:00:42 ET. The charged workers at the wait itself were not logged.
- The retained Prometheus sample for `aws-20261204-lanes` at 17:33:30 ET showed one progressing subpipeline and seven waiting subpipelines with lane assignments. `status_snapshot()` requires a visible load process for a running row. `load_lane_occupied` uses the scheduler's lane assignments and distinguishes claimed and running subpipelines.
- With a disposable PostgreSQL 16 server and a stated 8-worker limit, one empty session reading left 0 workers available because admission still charged the running process's declared workers. Two empty readings left 8 available. One tagged session idle in a transaction then left 7.
- Two concurrent `run_lane` workers each assigned distinct work, wrote a row using their tagged connections to disposable PostgreSQL 16, and completed. The exporter showed both occupied lanes while the transactions were open and no occupied lanes after completion. The proof used a test delivery writer in place of document processing.
- Step Functions aborted the execution at 17:35:48 ET. ECS recorded the task as stopped at 17:38:38 ET.

## Parts

- [x] Exercise 35 ready subpipelines after seven lanes complete earlier work. `test_seven_free_lanes_each_take_a_subpipeline_when_thirty_five_are_ready` passes on unchanged scheduler code (2026-12-04 17:58 ET).
- [x] Compare the hosted run with the reported assignment gap. Verified against the keeper's chain log, Step Functions execution history, and ECS task status (2026-12-04 17:58 ET).
- [x] Reconcile the exporter sample with lane ownership at the same timestamp. The historical Prometheus sample and CloudWatch assignments agree on eight occupied lanes. The exporter test failed with no occupied lanes before the fix and passed after it (2026-12-04 18:36 ET).
- [x] Verify lane occupancy and admission headroom with a disposable PostgreSQL 16 server and real tagged session readback (2026-12-04 18:36 ET).
- [ ] Reconcile a store-admission wait with session measurements from the same interval, including startup fallback and the peak from the current attempt.
- [x] Emit separate occupancy for claimed and running work. Verified through `test_lane_occupancy_includes_claimed_work_before_the_load_process_starts` (2026-12-04 18:36 ET).
- [x] Read lane ownership and terminal status from one state file reading. `test_a_snapshot_keeps_lane_ownership_and_completion_from_the_same_reading` reproduces duplicate occupancy when a lane takes its next subpipeline during sampling (2026-12-04 18:36 ET).
- [ ] Compare the separate dashboard panel with the exporter on the next hosted run.
- [x] Learning → skill: `skills/load-monitoring/SKILL.md` describes `load_lane_occupied`. `skills/data-operations/HOSTED-LOADS.md` describes the different readings used for store admission and the periodic store report (2026-12-04 18:36 ET).
