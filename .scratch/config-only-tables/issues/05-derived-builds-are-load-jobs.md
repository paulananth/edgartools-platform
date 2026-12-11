# The derived builds are subpipelines of rules/load-jobs.yaml

Type: task
Status: resolved
Blocked by: 02, 03, 04

## Question

The five builds are already steps of the company-facts `silver` target (`sources/sec.company-facts/source.yaml`,
`derive:`), found while working ticket 01; a load of several sources defers them, and `rebuild` (`silver derive`)
builds them once after the loads from the Python list `BUILDS`. Make that rebuild read the declared derive steps, so a
configuration-only load produces every table; declare a subpipeline only if the target step cannot carry it.

## Design to implement

- One subpipeline per table in `rules/load-jobs.yaml`: target `silver`, `waits_for` the load that fills what it reads
  (`company_fact` for splits and line items, `company_line_item` for measures), so measures wait for line items.
- `infer_dependencies.py` and the load-priority tests accept them; `load_jobs.py --finish` no longer rebuilds them.
- `silver derive` stays as the command that runs one declared build.

## Decision

No subpipeline is declared. The rebuild already reads the declared builds: `silver_derive.builds` takes every registered
spec with a `build`, ordered by what each reads (ticket 04 removed `BUILDS`), and every load's finish runs it
(`load_jobs.py --finish`, which a pipeline load runs by default). Building after all the loads is still needed: a
measure reads each filer's Company master (`lookups.company`, source `sec.company.v1`), which another subpipeline
masters, and company-facts does not wait for it; the change list records silver deliveries only, so a measure built
before its master arrives would keep "statement format unknown". The finish runs after every subpipeline, so it sees
every master. A subpipeline per table would repeat that order and add five load jobs for nothing (KISS).

## Parts

- [ ] ~~Failing test first: a load of the company-facts source ends with the five tables filled (fails today: they wait for `silver derive`)~~ skipped: the premise no longer holds; the finish's `silver derive` builds the declared tables (ticket 04), shown by the local run below
- [ ] ~~Subpipelines declared with their waits; dependency and priority tests pass~~ skipped: the finish carries the builds (Decision), so the ticket's own "only if" rules them out
- [x] A local run from `company_fact` to `company_measure` with no manual step: a disposable store (`local-test-stores.py up`, `deploy-silver.sh`, `rules deploy`), six company-facts cohort files loaded with `--defer-builds` as a load job does (19 s), then the finish's `silver derive` (7 s): `company_split` 2, `company_line_item` 2,093, `company_line_item_input` 196, `company_measure` 3,640, `company_measure_input` 9,164 rows, in the order each reads (2026-12-11 07:22 ET)
- [ ] ~~Hosted: register the changed specs as the deployer (`deploy-silver.sh`), run the load, read the five tables from Gold~~ skipped: no AWS in this work (operator rule); the next hosted load's finish runs the same `silver derive`
- [x] Learning → skill: data-operations HOSTED-LOADS says the finish builds the derived tables after the lookups, and why they wait for it (they may read masters other loads make); `load_jobs.py`'s usage says the same, and the init runbook gives the reason (2026-12-11 07:22 ET)
