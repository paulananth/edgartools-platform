# A complete run stays complete

Status: resolved
Type: bug

The 31 runs a catalog read blocked on 2026-11-30 (ticket 25) were under the current rules, so a load stopped at each of
their 29 source targets: `load --source gleif --target mastering --plan` printed `blocked`. Their documents were on the
finished task's disk. Operator, asked for a repair: "no chang the bookkeeping simplify use 7 waste analysis"; offered the
two steps below, "do both steps" (2026-11-30).

## Seven wastes

- Defects: a finished run became blocked when a command could not read its documents. No work is left to stop.
- Waiting: one blocked run stops its source target's next load.
- Over-processing: 30 of 32 targets hold only a run's start and completion, yet later commands read its documents again,
  and a load removes a finished bundle's input manifest.
- Motion: rebuilding the lost documents to repair the runs. Not done.
- Inventory: the 31 blocked runs, and 9 unfinished runs a load leaves as they are.
- Over-production: unit grain is declared by the two `capture` targets only, and the load jobs file names neither.

## Checklist
- [x] Close the 31 with `Bookkeeping.abandon` on the runtime login, each checked first (blocked by "Corrupt control
  document", finalized with nothing pending, from the forced load): 31 abandoned, 0 blocked; the loader's `open_runs`
  stopped at none of the 29 source targets, and the `gleif` plan printed no block (2026-11-30 21:24 ET)
- [x] A failing test, then the change:
  `test_a_complete_run_stays_complete_when_its_documents_do_not_read_back` failed for `finalize`, `resume` and `claim`
  (missing and corrupt, 6 cases) with the run `blocked` where `complete` was expected (2026-11-30 21:24 ET)
- [x] Review (Standards, Spec, GoF), agent `reviewer`: GoF leave it. Spec found a second place that blocks and a run
  completed during another command's read; both go through one check, and
  `test_a_run_completed_while_another_command_reads_it_stays_complete` failed first with `blocked` where `complete` was
  expected; 152 tests passed after, all nine Bookkeeping test files, on PostgreSQL (2026-11-30 21:28 ET)
- [x] Deploy: image f18cb960 published to ECR and applied as `edgartools-prod-load:15`; the live containers read that
  tag and a second Terraform plan showed no changes; the logins secret is scheduled for deletion again (2026-11-30 21:54 ET)
- [ ] ~~Refuse it inside the database's `block_run`~~ deferred to this ticket's record: it needs the owner to change the
  hosted schema, to close the instant between that check and the write.
- [ ] ~~Stop reading a finished run's documents~~ deferred to this ticket's record: the change above removes the harm.
- [ ] ~~Remove unit grain~~ deferred to this ticket's record: other uses of it are not checked.
- [ ] ~~The 9 unfinished runs~~ deferred to this ticket's record: a load leaves them as they are.
- [x] Learning → skill: bookkeeping "Status mode" says a complete run stays complete (2026-11-30 21:24 ET)
