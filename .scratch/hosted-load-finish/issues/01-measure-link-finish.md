# Measure the hosted link finish over its bound

Status: open
Type: task

The completed hosted load `hosted-reset-20261125` finished all 30 steps with no failed or open Bookkeeping runs. Its `finish` took 7.8 minutes; the runbook bound is five minutes. The load succeeded, but the finish-time acceptance remains open.

## Checklist
- [ ] Measure each finish phase on a real hosted run and identify the slowest phase.
- [ ] Fix only the measured bottleneck; preserve links and `master_binding` results.
- [ ] Verify the finish in five minutes or less, or report the remaining defect.
- [ ] Learning → skill: update `skills/data-operations/HOSTED-LOADS.md` if the measurement reveals a reusable rule; otherwise write "none".
