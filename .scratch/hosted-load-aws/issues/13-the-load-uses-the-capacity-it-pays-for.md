# The load uses the capacity it pays for

Status: claimed
Type: task

Operator, 2026-11-30: "Use the capacity to max all the lanes all workers do not waste".

Read on the running load `aws-20261130`, 08:16 to 08:25 ET: the database (2 cores, 8 GB) CPU 57 to 70 percent idle, mean
lock waiters up to 3.1, no memory error in its log; the state file's store line gave 12 of 8 workers in use and the
controller shed workers; the task used 4 to 9 of 16 vCPU and 4 to 6 of 120 GB; `company`, the longest chain, waited from
08:13 to 08:25 ET for the store while smaller steps held it.

Read over the whole load (08:12:20 to 10:01:47 ET, all 31 steps done, 8-worker limit, 120 GB task): database CPU idle
5.4 percent from 08:30 to 08:40 (store line: 7 workers in use at 08:33; 12 ten minutes before, 10 ten minutes after); 12 to 16 percent
idle with 9 to 14 percent I/O wait from 09:30 to 09:50, at 8 in use (ten-minute means). From 08:50 to 09:20, with 1 to
5 workers in use, 67 to 90 percent idle. Task peaks: 12.9 of 16 vCPU, 8,716 MiB, 23.6 GB of disk. Load tasks of
2026-11-27, which also copied the captures onto their disk, peaked at 11,098 MiB (15:37 to 16:47 ET) and at 46.76 GB of
disk (another, 17:17 to 19:00 ET). The store keeps the rule's 8 workers: it is nearly full at that many.

## Checklist
- [x] Read what limits the load: database, task and state file, read only (2026-11-30 08:27 ET).
- [ ] ~~The store's limit is 12 workers, set from those readings (`stores: hosted: workers`).~~ deferred to 14: over the whole load the database is nearly full at about the rule's 8 workers, so the next gain is the order steps are admitted in.
- [x] The store's limit is the rule's 8 workers: `test_the_store_carries_four_workers_a_core_and_half_its_memory_in_work_mem_shares` (2026-11-30 11:41 ET).
- [ ] ~~The task is 16 vCPU, 32 GB, 50 GB disk.~~ deferred to the 200 GB part below: 50 GB leaves too little room over what load tasks have used.
- [x] The task is 16 vCPU, 32 GB, 200 GB disk: about 0.65 USD an hour against 0.95 at 120 GB (list prices, an estimate); the peaks above fit it (2026-11-30 11:41 ET).
- [x] Read over the whole load: database, task and state file, read only (2026-11-30 11:41 ET).
- [ ] ~~Merged, built, deployed and the load restarted on it.~~ deferred to the two parts below: the load finished first, and a new one would skip every document.
- [x] Merged, built and deployed: #2277; the image's first build was refused by the public registry's download limit (429) and the rerun passed; task definition revision 10 runs that commit's image with 16 vCPU, 32768 MiB, 200 GiB, and a second plan changed nothing (2026-11-30 12:08 ET).
- [ ] ~~Read on the restarted load: database CPU, lock waiters, memory errors, workers in use; raise or lower from them.~~ deferred to the next part: the load finished first.
- [ ] On the next load of a new delivery: database CPU, lock waiters, memory errors and workers in use; the task's memory peak against 32 GB and its disk peak against 200 GB.
- [ ] ~~A step on the longest chain starts before smaller steps take the store's workers.~~ deferred to 14: admission takes steps in the order they ask.
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "The store bounds the load" (a limit is judged over a whole load; how `workers in use` passes it) (2026-11-30 11:41 ET).
