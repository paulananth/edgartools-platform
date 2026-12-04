# Rename the load levels in code: step to subpipeline where it means a load unit

Status: open

Handed to Codex (operator, 2026-12-04). Terms are in CONTEXT.md (PR #2421): Load, Pipeline (one source), Subpipeline (the unit a lane takes), Step (an operation inside a subpipeline; source.yaml keeps "step").

## Scope (measured on origin/main, 2026-12-04)

- 5,792 lines in 820 files mention step or steps. Most are not load units and must not change.
- Largest: skills/data-operations/scripts/load_jobs.py (450), tests/unit/test_load_jobs.py (392), edgar_warehouse/bookkeeping/clean/config.py (103), mdm/target_manifest.py (91), rules/catalog.py (87).
- skills/data-operations/HOSTED-LOADS.md has about 70 lines that mean subpipeline; SKILL.md about 40.

## Parts

- [ ] Do this after the scheduler fix in 02-lanes-leave-ready-subpipelines.md lands: the image that runs loads is built from main, so a rename first changes the running image.
- [ ] Runbooks and skills: change prose that means subpipeline (about 110 lines), keep source.yaml steps.
- [ ] rules/load-jobs.yaml header comment and the key names the loader reads, with a test that the file still loads.
- [ ] load_jobs.py and tests/unit/test_load_jobs.py identifiers and messages.
- [ ] Exporter and dashboard labels (step= in load_step_info): decide with the operator; a rename here breaks Grafana queries.
- [ ] Learning → skill: data-operations, the terms in one place.
