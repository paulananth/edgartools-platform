# Rename the load levels in code: step to subpipeline where it means a load unit

Status: resolved

Handed to Codex (operator, 2026-12-04). Terms are in CONTEXT.md (PR #2421): Load, Pipeline (one source), Subpipeline (the unit a lane takes), Step (an operation inside a subpipeline; source.yaml keeps "step").

## Scope (measured on origin/main, 2026-12-04)

- 5,792 lines in 820 files mention step or steps. Most are not load units and must not change.
- Largest: skills/data-operations/scripts/load_jobs.py (450), tests/unit/test_load_jobs.py (392), edgar_warehouse/bookkeeping/clean/config.py (103), mdm/target_manifest.py (91), rules/catalog.py (87).
- skills/data-operations/HOSTED-LOADS.md has about 70 lines that mean subpipeline; SKILL.md about 40.

## Parts

- [x] Start after ticket 02's fix lands. Verified the ticket 02 exporter fix from PR #2425 on `origin/main` (2026-12-04 18:55 ET).
- [x] Use subpipeline in the load runbooks and skills. Verified that `sources/**` has no changes and source configuration tests still read the `steps` key (2026-12-04 18:55 ET).
- [x] Use `subpipelines` in `rules/load-jobs.yaml`. The loader resolves all 123 entries identically to the baseline and the defaults test verifies both configuration keys (2026-12-04 18:55 ET).
- [x] Rename loader identifiers and operator messages. Tests verify scheduler behavior and equivalent Step Functions input from `--subpipelines` and `--steps` (2026-12-04 18:55 ET).
- [x] Coordinate exporter metrics, labels, relay, and Grafana queries as requested by the operator. Include the preserved Lanes in use now panel. Prometheus accepted 22 panel queries and three annotation queries and returned 123 historical subpipelines with the current label (2026-12-04 18:55 ET).
- [x] Learning → skill: `skills/data-operations/SKILL.md` defines the terms and the execution input field. `skills/load-monitoring/SKILL.md` documents the metric names and dashboard rollout order (2026-12-04 18:55 ET).
