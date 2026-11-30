# A hosted load depends on neither the Mac nor the repository

Status: claimed
Type: task

Operator, 2026-11-30: "fix the issue with load not starting first"; "check every source for startability"; "all data is
already copied from mac to aws, only thihing is the config source file location is not configured properly it must be
decoupled from mac location"; "load must not depend on repo or the mac except for open metadata and grafana"; "no local
logging only cloud watch logging in aws"; "why are you keep copying files you already did this once"; "you should be
processing files from s3 not from a disk"; "fix the run book and data operations skills".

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
- [ ] ~~The captures copy prints its progress and fails within its own bound.~~ deferred: the task copies no captures. Checked (2026-11-30 07:09 ET).
- [x] The `keep` container sends every log line, the last before the stop included: `keep_logs.py` run in the loader image, stopped in 0.3 s with every line sent (2026-11-30 07:53 ET).
- [ ] ~~Prove it: a plan of every step on the load task, started with no Mac script.~~ deferred to the real hosted load below: the run was stopped (operator: no copy without a check); the same plan had already passed in the task's layout.
- [x] A load reads the captures from S3 where they are; the task copies none of them: `raw_capture.located`, no copy step in the task definition (`tests/unit/test_capture_in_s3.py`; live proofs below) (2026-11-30 07:35 ET).
- [x] The log lines the `keep` container sends to CloudWatch hide database addresses and secrets: `keep_logs.py`, run in the loader image, sent every line on stop with the address hidden (`test_no_database_address_or_secret_is_sent`) (2026-11-30 07:35 ET).
- [ ] ~~The worker's own output stream passes the same redaction.~~ deferred to 12: that stream is each task's raw output, which this change leaves as it is.
- [x] A task left running or a load execution still running blocks the next load, and a task not yet listed is waited for: AWS `test-state` and the Choice tests (2026-11-30 07:53 ET).
- [x] The task ends itself once its run is over: `tests/unit/test_keep_logs.py` (an abort has not been run live) (2026-11-30 07:53 ET).
- [x] Documents in S3 are read 32 at once: in region one read took 49.4 ms alone and 2.6 ms among 32 (one-off task, 1,024 company documents); a streamed source with companion files and a 13F source then loaded from S3 into disposable stores (2026-11-30 07:53 ET).
- [x] Third review round fixed: companion files fetched ahead across a step's units (`test_companions_in_s3_are_fetched_together_though_each_unit_holds_one_file` failed on the earlier loop), a total bound on what is held ahead, one S3 client a process (2026-11-30 08:00 ET).
- [x] The `company` and `ipo` steps' times reading from S3, measured in the real hosted load (`ipo` reads one document a unit): `company` 76,380 documents, 08:25:48 to 08:42:52 ET; `ipo` 76,230 documents, 08:32:40 to 09:12:54 ET (state file of `aws-20261130`; both include the controller's moves) (2026-11-30 11:41 ET).
- [x] Second review round (Standards, Spec) fixed: redaction forms, the AWS restart text, the one-load guard, recorded branch answers, the GLEIF pairing read from S3 (2026-11-30 07:53 ET).
- [x] Publishing captures checks the listings first and copies only what the bucket lacks (`test_publishing_captures_checks_each_folder_and_copies_only_where_the_bucket_lacks_a_file`) (2026-11-30 07:35 ET).
- [x] Runbooks, skills and the load chat describe the load that reads S3 and starts as one execution (grep for the copy step and old launch lines finds none; load chat tests 2 passed) (2026-11-30 07:35 ET).
- [x] Prove it: every step planned from S3 against the hosted stores (read only): 31 steps in 212 s, none blocked, the same 31 lines as the earlier plan from disk (this Mac, branch code) (2026-11-30 07:35 ET).
- [x] Prove it: sources loaded from S3 into disposable stores: 13F filings (silver, 10 documents) and one N-CEN registrant quarter (mastering, 459 records); each rerun loaded nothing (2026-11-30 07:35 ET).
- [x] Prove it: a real hosted load: `aws-20261130` succeeded, 08:12:20 to 10:01:47 ET, 31 of 31 steps done, no failure or retry; no execution or task left running (2026-11-30 11:41 ET).
- [x] Code review (Standards, Spec, GoF) and merge: #2274 on main (2026-11-30 11:41 ET).
- [x] The merged commit's image published to ECR and deployed; the mirror refresh seen in a load: `aws-20261130` ran that image and its `Refresh the mirror` state applied it (2026-11-30 11:41 ET).
- [ ] Set the `ECR_PUSH_ROLE_ARN` repository variable, so the build publishes to ECR without an operator.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "Where a load runs" (a start needs nothing outside AWS; a load reads S3 where it is, many objects at once) and `skills/testing/SKILL.md`, "Never copy without a check", both on main (2026-11-30 11:41 ET).
