# A priority 1 step may take 50% more store workers

Status: open
Type: task

Operator, 2026-11-30: "50% more workers When a priority load is waiting". In the forced load of that day `gleif`
(priority 1) waited 16 minutes for a store worker while the hosted store's 8 were taken.

A priority 1 step may take the store's `priority_extra_percent` (50 on `hosted`) more than the store carries, or than
the limit a running load states. Steps of a lower priority do not.

## Checklist
- [x] A failing test, then the change: `test_a_priority_1_step_may_take_half_as_many_store_workers_again` found 0 where 4 were expected; 329 passed after (2026-11-30 18:29 ET)
- [x] Review (Standards, Spec, GoF): GoF leave it; the dated quote left the rules comment; Spec found the choice and the restart below (2026-11-30 18:45 ET)
- [x] Operator's choice, "A": a one-document priority 1 step starts once one of the 12 is free, with all of its own, so the
  store can reach 19 (11 in use, plus 8). Shown by
  `test_a_one_document_priority_1_step_starts_with_all_its_workers_while_one_of_the_extra_ones_is_free`, which waited
  with the extra set to 0 (2026-11-30 20:34 ET)
- [ ] ~~A moved lower-priority step restarts without waiting while a priority 1 step waits~~ deferred to this ticket's
  record: a restart takes back what it gave up, and the controller raises nothing while a step waits.
- [x] Deploy: image 61715c2d published to ECR and applied as `edgartools-prod-load:14`; the live containers read that tag
  and a second Terraform plan showed no changes; the logins secret is scheduled for deletion again (2026-11-30 21:09 ET)
- [ ] Seen on a deployed load: a priority 1 step starting past the limit, and the store with no `53200` error.
- [x] Learning → skill: data-operations HOSTED-LOADS, "The store bounds the load", states the extra workers, how far a
  one-document step takes the total, and the memory they can pass (2026-11-30 20:34 ET)
