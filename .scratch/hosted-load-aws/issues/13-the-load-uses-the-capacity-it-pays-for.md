# The load uses the capacity it pays for

Status: claimed
Type: task

Operator, 2026-11-30: "Use the capacity to max all the lanes all workers do not waste".

Read on the running load `aws-20261130`, 08:16 to 08:25 ET: the database (2 cores, 8 GB) CPU 57 to 70 percent idle, mean
lock waiters up to 3.1, no memory error in its log; the state file's store line gave 12 of 8 workers in use and the
controller shed workers; the task used 4 to 9 of 16 vCPU and 4 to 6 of 120 GB; `company`, the longest chain, waited from
08:13 to 08:25 ET for the store while smaller steps held it.

Read over the whole load (08:12:20 to 10:01:47 ET, all 31 steps done, 8-worker limit, 120 GB task): database CPU idle
5.4 percent (ten-minute mean) at 08:30, after the store line gave 12 workers in use; 12 to 16 percent idle with 9 to 14
percent I/O wait from 09:30 to 09:40 at 8 in use; 67 to 90 percent idle from 08:50 to 09:10, when few steps were left.
Task peaks: 12.9 of 16 vCPU, 8,716 MiB, 23.6 GB of disk. Load tasks of 2026-11-27 peaked at 11,098 MiB (15:37 to 16:47
ET) and at 46.76 GB of disk (another, 17:17 to 19:00 ET). The store keeps the rule's 8 workers.

## Checklist
- [x] Read what limits the load: database, task and state file, read only (2026-11-30 08:27 ET).
- [ ] ~~The store's limit is 12 workers, set from those readings.~~ dropped: the whole load's readings fill the database at 12 in use and nearly at 8; those readings covered its first minutes only.
- [x] The store's limit is the rule's 8 workers: `test_the_store_carries_four_workers_a_core_and_half_its_memory_in_work_mem_shares` (2026-11-30 11:41 ET).
- [x] The task is 16 vCPU, 32 GB, 200 GB disk: about 0.65 USD an hour against 0.95 at 120 GB (list prices, an estimate); the peaks above fit it (2026-11-30 11:41 ET).
- [x] Read over the whole load: database, task and state file, read only (2026-11-30 11:41 ET).
- [ ] Merged, built and deployed.
- [ ] ~~The load restarted on it, and read.~~ dropped: the load finished first, and a new one would skip every document.
- [ ] On the next load of a new delivery: task memory and disk peaks within the 32 GB task, database CPU and workers in use.
- [ ] ~~A step on the longest chain starts before smaller steps take the store's workers.~~ deferred to 14: admission takes steps in the order they ask.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "The store bounds the load" (a limit is judged over a whole load; how `workers in use` passes it) (2026-11-30 11:41 ET).
