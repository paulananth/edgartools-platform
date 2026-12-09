# The derived builds are subpipelines of rules/load-jobs.yaml

Type: task
Status: open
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

## Parts

- [ ] Failing test first: a load of the company-facts source ends with the five tables filled (fails today: they wait for `silver derive`)
- [ ] Subpipelines declared with their waits; dependency and priority tests pass
- [ ] A local run from `company_fact` to `company_measure` with no manual step
- [ ] Hosted: register the changed specs as the deployer (`deploy-silver.sh`), run the load, read the five tables from Gold
- [ ] Learning → skill: data-operations HOSTED-LOADS drops the separate rebuild step; or "none"
