# A priority 1 step may take 50% more store workers

Status: open
Type: task

Operator, 2026-11-30: "50% more workers When a priority load is waiting". In the forced load of that day `gleif`
(priority 1) waited 16 minutes for a store worker while the hosted store's 8 were taken.

A priority 1 step may take the store's `priority_extra_percent` (50 on `hosted`) more than the store carries, or than
the limit a running load states. Steps of a lower priority do not.

## Checklist
- [x] A failing test, then the change: `test_a_priority_1_step_may_take_half_as_many_store_workers_again` found 0 where 4 were expected; 329 passed after (2026-11-30 18:29 ET)
- [x] Learning → skill: data-operations HOSTED-LOADS, "The store bounds the load", states the extra workers and the memory they can pass (2026-11-30 18:29 ET)
- [ ] Review (Standards, Spec, GoF) of this change.
- [ ] Deploy: the loader image, before the next load.
- [ ] Seen on a deployed load: a priority 1 step starting past the limit, and the store with no `53200` error.
