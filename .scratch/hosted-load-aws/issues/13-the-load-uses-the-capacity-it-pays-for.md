# The load uses the capacity it pays for

Status: claimed
Type: task

Operator, 2026-11-30: "Use the capacity to max all the lanes all workers do not waste".

Read on the running load `aws-20261130`, 08:16 to 08:25 ET: the database (2 cores, 8 GB) CPU 57 to 70 percent idle, mean
lock waiters up to 3.1, no memory error in its log; the state file's store line gave 12 of 8 workers in use and the
controller shed workers; the task used 4 to 9 of 16 vCPU and 4 to 6 of 120 GB; `company`, the longest chain, waited from
08:13 to 08:25 ET for the store while smaller steps held it.

## Checklist
- [x] Read what limits the load: database, task and state file, read only (2026-11-30 08:27 ET).
- [x] The store's limit is 12 workers, set from those readings (`stores: hosted: workers`): `test_the_store_carries_four_workers_a_core_and_half_its_memory_in_work_mem_shares` (`read`), `test_a_stores_stated_limit_that_is_no_positive_whole_number_stops_the_load` (2026-11-30 08:27 ET).
- [x] The task is 16 vCPU, 32 GB, 50 GB disk: about 0.65 USD an hour against 0.95 (list prices, an estimate) (2026-11-30 08:27 ET).
- [ ] Merged, built, deployed and the load restarted on it.
- [ ] Read on the restarted load: database CPU, lock waiters, memory errors, workers in use; raise or lower from them.
- [ ] ~~A step on the longest chain starts before smaller steps take the store's workers.~~ deferred to 14: admission takes steps in the order they ask.
- [ ] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "The store bounds the load".
