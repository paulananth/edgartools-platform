# pipeline-orchestration: Specify generic verification

Type: task
Status: claimed
Priority: P3
Blocked by: 05, 47, 53, 59, 88, 99
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [pipeline-orchestration](../../../skills/pipeline-orchestration/SKILL.md)
Step: 5 of 6
Skill dependencies: data-operations, bookkeeping, change-journal
Applicability: Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a disabled schedule, a failed dependency, a restart and an explicit switch-on boundary.

Required observable proof: assert dependency order, failure propagation and restart behavior with the shared workflow harness without implicitly enabling a real schedule. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/pipeline-orchestration/SKILL.md: Establish the runnable pipeline, Keep execution ownership intact, Prove and operate. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [bookkeeping: Specify generic verification](./47-bookkeeping-generic-verification.md); [change-journal: Specify generic verification](./53-change-journal-generic-verification.md); [data-operations: Specify generic verification](./59-data-operations-generic-verification.md); [pipeline-orchestration: Make progress resumable](./88-pipeline-orchestration-resume.md)

Priority rationale: Scheduling follows a verified runnable source.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [ ] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation.
- [ ] Use the existing generic path to assert dependency order, failure propagation and restart behavior with the shared workflow harness without implicitly enabling a real schedule.
- [ ] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Proposed scenarios — approval required

Use invented dependencies and pinned inputs in the existing workflow and
controller harnesses. Keep platform readback, controller state and stored
source effects separate. No real timer, hosted execution, shared-store load
or provider request. Approval covers the scenario design and bounded local
checks only, not deployment or switch-on.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Disabled timer does not dispatch | A qualified isolated test workflow and a disabled timer at one known trigger boundary. | Let the test trigger become due without changing the timer. | Inspect the timer's disabled state and execution history: no execution or new worker work exists for that trigger. A manual run or offline plan is not this proof. |
| S2 — Failed dependency blocks only downstream work | An invented three-stage dependency chain and one independent target in the [shared scheduler contract](../../../tests/contracts/test_load_scheduling.py). | Supply the failed prerequisite to the existing selector, then supply verified completion of it and its dependent in order. | The failed branch blocks both descendants, the independent target stays eligible, and a dependent becomes eligible only after all of its own waits are verified. A selected item is not a completed load. |
| S3 — Restart preserves matching progress but refuses stale completion | A stopped run's state record with one completed step and one finishable dependent, and the original store identity and generation. | Reopen state with the same scope and then a different generation in the [controller harness](../../../tests/contracts/test_load_scheduling.py). | Matching state retains completed work and selects only the unfinished dependent. A recreated store at the same address cannot inherit completion, and the old evidence remains readable. Reuse the retained same-run durable proof separately; the controller check itself never starts a worker. |
| S4 — Exact switch-on approval is a separate gate | A verified isolated timer and matching disabled-state readback, with either no approval, approval for a different revision, or approval for this exact schedule. | Submit each case to the supported test-only switch-on path. | Missing and stale authority cause no enablement or dispatch. Only the exact approved case changes the fixture timer state, with separate readback and no change to any real timer. |

## Capability gap and retained evidence

[Qualify recurring dispatch on an isolated timer](99-pipeline-orchestration-isolated-timer-proof.md)
owns the missing timer path for S1 and S4. The local wrapper starts a
workflow explicitly; the hosted module defines load workflows but not their
recurring timer. The [resume walkthrough](88-pipeline-orchestration-resume.md#staged-resume-walkthrough)
routes a supplied authorization state; it does not enforce switch-on or
observe a timer. Do not substitute those results for the missing proof.

S2 and S3 can use the existing bounded controller path after approval.
The [Bookkeeping same-run proof](47-bookkeeping-generic-verification.md#answer)
already verified retained extraction, exact stored results and no replacement
run, while the [Journal proof](53-change-journal-generic-verification.md#answer)
verified delivery recovery without re-entering workers. Keep those as
separate evidence and do not rerun a completed workload for this proposal.

Baseline `a0955f276`; installed orchestration entrypoint and AWS reference
matched the repository. No test code or skill changes, scenario execution,
AWS or provider requests, scheduler changes, or store actions took place.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
