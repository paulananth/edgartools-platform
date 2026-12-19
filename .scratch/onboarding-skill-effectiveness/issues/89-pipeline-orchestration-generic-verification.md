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

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all four go ahead” for [S1–S4](#approved-scenarios), limited to the design and bounded local checks. (2026-12-19 08:30 ET)
- [x] Use the shared controller harness to assert dependency order, failure propagation and restart behavior (S2–S3), without enabling a schedule. Both [controller contracts](../../../tests/contracts/test_load_scheduling.py) passed with network and subprocess execution denied. (2026-12-19 08:31 ET)
- [x] Record the S2–S3 controller outcomes and limits. [Controller verification results](#controller-verification-results) distinguishes fixture state and dispatch eligibility from durable source results and timer readback. (2026-12-19 08:31 ET)
- [ ] Verify disabled timer behavior and exact switch-on authority (S1 and S4) after [Qualify recurring dispatch on an isolated timer](99-pipeline-orchestration-isolated-timer-proof.md).
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Approved scenarios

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

The [Bookkeeping same-run proof](47-bookkeeping-generic-verification.md#answer)
verified retained extraction, exact stored results and no replacement run.
The [Journal proof](53-change-journal-generic-verification.md#answer) verified
delivery recovery without re-entering workers. Neither workload was repeated.

## Controller verification results

| Scenario | Observed |
| --- | --- |
| S2 — Failed dependency | A failed prerequisite left only the independent target eligible and blocked both descendants. Completion of the prerequisite admitted its direct consumer but not the final stage. Completion of both prerequisites admitted the final stage. |
| S3 — Matching and stale restart | In a temporary state file, the original generation preserved the completed step and selected only its unfinished dependent. A changed generation at the same store identity set the earlier state aside and made only the prerequisite eligible. The archived completion was still readable. |

`pytest -q -p no:cacheprovider tests/contracts/test_load_scheduling.py`
under offline Python 3.12 with network sockets and child processes denied:
**2 passed in 0.07 s**. No local Hatchet container was running; the controller
contracts ran directly. No AWS, provider, worker or store action took place.
This is controller evidence, not a restarted workflow, a new source result
or live timer behavior.

Baseline `a0955f276`; the installed orchestration entrypoint and AWS
reference matched the repository at proposal time. The
[controller evidence PR](https://github.com/paulananth/edgartools-platform/pull/2843)
records the approved scope and publishes the isolated timer prerequisite.
The ticket stays **incomplete**: S1 and S4, final proof publication and
Learning → skill remain unchecked.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
