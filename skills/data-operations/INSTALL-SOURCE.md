# Operate one onboarded source

Part of the `data-operations` skill: [SKILL.md](SKILL.md) says when to read this.

## Operate one onboarded source

Use this after Data Onboarding has prepared the source and its required Silver tables, and Bookkeeping has declared the load subpipelines. `rules/source-sequence.yaml` names the run target: `after` is preferred order; `requires` is a dependency.

1. **Check the wiring.** Select that source alone:
   ```bash
   edgar-warehouse rules sequence check --source <name>
   ```
   Exit 0 and status `configured` means its `target` is a declared Bookkeeping
   target whose steps have workers. Exit 3 with `source_target_not_configured`
   means stop only when that source's `source.yaml` declares no Bookkeeping
   target. The inventory holds one `target`. A source that declares several,
   and whose sequence comment names them in order, is wired: run those
   targets in that order; `rules/source-sequence.yaml` gives the order of
   sources, and a domain skill gives a domain's. Do not add a second inventory
   field, and do not submit another source in its place. A successful check does
   not start a run. Detail is in
   `docs/specs/source-sequencing.md` in the repository.
2. **Check it.** `edgar-warehouse rules check --source <name>`. The files under `rules/` are the rules: nothing
   is saved, approved or activated first.
3. **Verify prerequisites.** The load registers the source's Dataset Contracts, stops when the rules files' merge policy is not deployed (`rules deploy`), and checks each required Silver table against the approved spec before submission. Route a missing or mismatched source table to Data Onboarding and a missing store schema to Data Platform. A rules change that shifts a recorded answer (a mapper outcome, the cohort hash, the mastering records) is recorded with `uv run --no-sync python scripts/dev/record_answers.py`, never by editing a test: it prints each key it changed, and a second run changes nothing.
4. **Load it.** Run the configured target over retained captures through [Load a capture](SKILL.md#load-a-capture).

A test of this path, and how to clear that test, is
Test and clear a source run (Edgar Intelligence daily-run runbook).

## New-source handoff

Data Onboarding owns source files, source sequence, target declarations, Silver specs and first-time source-table registration. Bookkeeping owns load-job configuration. Data Platform owns store schemas and applies approved specs through its generic deployment and mirror procedures. Data Operations checks readiness and runs configured loads; it does not create these artifacts or tables.

For a new feed or domain, follow [Data Onboarding](../data-onboarding/SKILL.md) and its [table procedure](../data-onboarding/TARGETS.md). After configuration, load subpipelines, source-specific tables and mirror readiness are complete, use [HOSTED-LOAD-ONETIME.md](HOSTED-LOAD-ONETIME.md) for the first hosted load and [HOSTED-LOAD-DAILY.md](HOSTED-LOAD-DAILY.md) for recurring deliveries.
