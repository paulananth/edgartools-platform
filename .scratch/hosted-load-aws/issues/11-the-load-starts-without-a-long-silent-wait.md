# A hosted load depends on neither the Mac nor the repository

Status: claimed
Type: task

Operator, 2026-11-30: "fix the issue with load not starting first"; "check every source for startability"; "all data is
already copied from mac to aws, only thihing is the config source file location is not configured properly it must be
decoupled from mac location"; "load must not depend on repo or the mac except for open metadata and grafana"; "no local
logging only cloud watch logging in aws".

An AWS load waited for the task's `fetch` container to copy the captures before its worker started. The copy logged nothing
and had no time bound of its own, so a long copy could not be told from a hung one. Measured with Container Insights on
three load tasks of 2026-11-29 ET: two fetches ended about 6 minutes after the task was created and their worker passed
readiness; the third was still copying when it was stopped, 8.4 minutes after. A fetch-only test task on 2026-11-30 ET with
the CLI's native transfer client copied 121,359 files (7,722,917,703 bytes) in 326 s: no material gain, so it is not used.

"No local logging" is read as: a hosted load's log is in CloudWatch; nothing keeps a copy on the Mac.

## Checklist
- [x] Find why the last load did not start: stopped while still copying (Container Insights and CloudTrail, 2026-11-30 07:00 ET).
- [x] Measure the fetch on the load task with the native transfer client: 326 s, file count equal to the bucket's (test task, 2026-11-30 06:48 ET).
- [x] Startability, files: 18 delivery folders match between the Mac and `load/` by name and size; 20 sources each have a load step (2026-11-30 07:00 ET).
- [x] Startability, plans: 31 steps planned in the loader image against the hosted stores, none blocked, Mac layout (2026-11-30 07:00 ET).
- [x] Startability, plans with no Mac location visible: the same 31 steps in the task's layout, identical results (2026-11-30 07:09 ET).
- [x] A start copies no captures and needs no Docker, repository or Terraform: one execution of the run state machine; deploy and publish are their own scripts (definition validated by AWS, `terraform validate`, 2026-11-30 07:09 ET; live proof below).
- [x] AWS starts and ends the task itself; every way out after the start stops it (`test_once_the_aws_load_task_is_started_no_way_ends_the_load_without_stopping_it`, 2026-11-30 07:09 ET).
- [x] The mirror refresh runs in the load, from the image; its failure leaves the load done (`test_after_a_load_the_mirror_is_refreshed_a_plan_never_does_and_a_failed_refresh_leaves_the_load_done`, 2026-11-30 07:09 ET).
- [x] A hosted load's log is in CloudWatch only: the exporter serves no log, nothing reads a copied log; the catalog publish reads CloudWatch into a folder it removes (552 skill and load tests pass, 2026-11-30 07:09 ET).
- [x] The fetch prints its progress and fails within its own bound: success, failed copy and over-long copy run as rendered in the task's image (2026-11-30 07:09 ET).
- [x] The `keep` container sends every log line, the last before the stop included: run as rendered in the task's image (2026-11-30 07:09 ET).
- [ ] Prove it: a plan of every step on the load task, started with no Mac script.
- [ ] Prove it: a real hosted load.
- [ ] Code review (Standards, Spec, GoF) and merge.
- [ ] The merged commit's image published to ECR and deployed; the mirror refresh seen in a load.
- [ ] Set the `ECR_PUSH_ROLE_ARN` repository variable, so the build publishes to ECR without an operator.
- [ ] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "Where a load runs" (a start needs nothing outside AWS).
