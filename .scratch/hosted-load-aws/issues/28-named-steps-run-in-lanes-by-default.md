# 28: Named steps run in the lanes at once, by default

Status: open
Type: task
Owner: claude (operator, 2026-12-07: "inlanes: true is default add it to script and skills")

## Problem and root cause

A hosted load started with `steps` and no `inlanes` ran its steps one after another: of 14 steps one ran, the rest waited
(memory 98% free, 2 workers of a store limit of 48). The input field that makes the lanes take them at once was optional and
off, so the safe-looking input was the slow one. The first run, `reevaluate-reviews-20261207-190235`, was stopped after 8 minutes.

## Checklist

- [x] Test first: `test_named_steps_run_in_their_lanes_at_once_unless_told_to_run_in_order_and_a_restart_repeats_nothing_done` failed (`Mode` chose `Begin` for named steps with no `inlanes`), passes after (2026-12-07 19:14 ET)
- [x] `state-machine.asl.json`: named steps go to the lanes; only `"inlanes": false` runs them in order; both machine comments say so (2026-12-07 19:14 ET)
- [x] `load.sh`: the `--in-lanes` flag is gone, named subpipelines run in the lanes (2026-12-07 19:14 ET)
- [x] `HOSTED-LOADS.md` says the default and the opt-out (2026-12-07 19:14 ET)
- [ ] The Terraform root `infra/terraform/load-machine` applies the new machine (`aws-deploy.sh`): needs the operator's word; until then pass `"inlanes": true`
- [ ] Learning → skill: `data-operations/HOSTED-LOADS.md`, the input line (done in this change)
