# Verify lane occupancy and store admission during the hosted load

Status: open

Follow-up evidence for ticket 02 in [PR #2422](https://github.com/paulananth/edgartools-platform/pull/2422).

## Evidence

- `aws-20261204-lanes` ran loader commit `204414b8466b1bc7b9e047316d10380bb5e951d1`. The scheduler, load rules, and scheduler tests are identical between that commit and the starting `main` commit `b16626bf1`.
- The CloudWatch keeper stream for the ECS task recorded assignments across all eight lanes from 17:30 through 17:36 ET on 2026-12-04. From 17:33:00 through 17:36:13 ET, each of the eight lanes took a new subpipeline at the same logged second its previous subpipeline completed. These records contradict the reported gap in assignments.
- The store showed 0 of 8 workers at 17:31:00 ET while the scheduler was assigning work. Five subpipelines reported waiting for store workers at 16:56:07 ET. The next periodic store reading showed 0 of 8 at 17:00:42 ET. A simultaneous reading at 16:56:07 ET is still needed to tie that wait to measured session usage.
- `status_snapshot()` builds its running rows from subpipelines with a recorded attempt and a visible load process. A lane can hold a subpipeline outside that definition. The run's exporter sample still needs to be reconciled with the matching scheduler state.
- Step Functions aborted the execution at 17:35:48 ET. ECS recorded the task as stopped at 17:38:38 ET.

## Parts

- [x] Exercise 35 ready subpipelines after seven lanes complete earlier work. `test_seven_free_lanes_each_take_a_subpipeline_when_thirty_five_are_ready` passes on unchanged scheduler code (2026-12-04 17:58 ET).
- [x] Compare the hosted run with the reported assignment gap. Verified against the keeper's chain log, Step Functions execution history, and ECS task status (2026-12-04 17:58 ET).
- [ ] Reconcile the exporter sample with lane ownership at the same timestamp and reproduce any discrepancy through the status snapshot.
- [ ] Reconcile a store-admission wait with session measurements from the same interval, including startup fallback and the peak from the current attempt.
- [ ] Apply and verify a fix if the reconciliation identifies a reproducible fault. Use a disposable store for the multi-lane proof and compare the dashboard on the next hosted run.
- [ ] Learning → skill: record the verified guidance for lane occupancy and store admission in `skills/data-operations/HOSTED-LOADS.md`.
