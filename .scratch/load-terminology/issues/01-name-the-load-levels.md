# Name the load levels: load, pipeline, subpipeline, step, lane

Status: open

The operator set the terms (2026-12-04): a load is the whole run; each source is a pipeline; the unit a lane takes is a subpipeline, scheduled automatically by dependency and lane availability; a step is an operation inside a subpipeline (source.yaml keeps "step").

## Parts

- [x] CONTEXT.md defines Load, Pipeline, Subpipeline, Step and Lane (2026-12-04 17:23 ET)
- [x] HOSTED-LOADS.md lane bullets say subpipeline and state the automatic scheduling (2026-12-04 17:23 ET)
- [ ] skills/data-operations/HOSTED-LOADS.md: the remaining "step" mentions that mean a subpipeline (about 70 lines)
- [ ] skills/data-operations/SKILL.md: the "step" mentions that mean a subpipeline (about 40 lines)
- [ ] docs/runbooks/edgar-intelligence/init.md and other runbooks that name a subpipeline as a step
- [ ] rules/load-jobs.yaml header comment uses the terms
- [ ] Code identifiers (skills/data-operations/scripts/load_jobs.py, tests, state machine): separate PR after the running load ends; needs a new image
- [ ] Learning → skill: data-operations HOSTED-LOADS.md now carries the terms
