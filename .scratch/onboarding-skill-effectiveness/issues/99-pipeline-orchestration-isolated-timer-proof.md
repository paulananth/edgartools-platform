# Qualify recurring dispatch on an isolated timer

Type: task
Status: open
Priority: P3
Blocked by: 88
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)

## Question

Which supported isolated timer and qualification path can demonstrate that disabled schedules dispatch nothing and that only authorization for the exact timer revision permits switch-on?

## Evidence

[Pipeline Orchestration: Specify generic verification](89-pipeline-orchestration-generic-verification.md) needs stored timer-state readback and execution history, separate from source completion. The [controller cases](../../../tests/contracts/test_load_scheduling.py) check eligibility and store generation, not time-based triggers. The [local workflow wrapper](../../../infra/load-pipeline/load.sh) starts executions explicitly, and the [hosted definition](../../../infra/terraform/load-machine/main.tf) defines the load workflows. Neither path implements the recurring timer and switch-on proof. A successful manual run or an offline handoff must not be reported as timer qualification.

## Acceptance checklist

- [ ] Identify a supported isolated timer/workflow target, fixture-only scope, and a read-only way to observe timer state, execution history and affected resource identity.
- [ ] Define how switch-on is bound to the exact schedule, revision and environment and fails closed on missing or stale approval.
- [ ] Qualify disabled-state and exact-approval behavior with an invented fixture only. No shared or hosted timer changes are authorized by this ticket.
- [ ] Publish the qualification evidence, cleanup and named handoff to the orchestration verification ticket.
- [ ] Learning → skill: name the owning skill section or record none.
