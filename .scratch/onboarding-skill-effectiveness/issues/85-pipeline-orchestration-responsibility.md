# pipeline-orchestration: Define one responsibility

Type: task
Status: resolved
Priority: P3
Blocked by: 01, 43, 49, 55
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [pipeline-orchestration](../../../skills/pipeline-orchestration/SKILL.md)
Step: 1 of 6
Skill dependencies: data-operations, bookkeeping, change-journal
Applicability: Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Own schedule and lifecycle configuration after the source is runnable, preserving execution and delivery ownership.

Inventory existing instructions against the neighboring owners: data-operations runs source work; bookkeeping owns execution state and change-journal owns delivery. Reconcile the current index and references before moving any text.

Start from skills/pipeline-orchestration/SKILL.md: Establish the runnable pipeline, Keep execution ownership intact, Prove and operate. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [bookkeeping: Define one responsibility](./43-bookkeeping-responsibility.md); [change-journal: Define one responsibility](./49-change-journal-responsibility.md); [data-operations: Define one responsibility](./55-data-operations-responsibility.md)

Priority rationale: Scheduling follows a verified runnable source.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List decisions, inputs and outputs owned here using current repository evidence. The [skill contract](../../../skills/pipeline-orchestration/SKILL.md) and [ownership index](../../../skills/data-platform/OWNERSHIP.md#the-contract) specify inputs, dispatch decisions and lifecycle evidence. (2026-12-17 18:53 ET)
- [x] Assign each overlapping responsibility one authoritative owner and a named handoff. [Execution ownership](../../../skills/pipeline-orchestration/SKILL.md#keep-execution-ownership-intact) separates the operational verdict, run control, durable delivery and hosted deployment. (2026-12-17 18:53 ET)
- [x] Demonstrate the boundary on a disabled schedule, a failed dependency, a restart and an explicit switch-on boundary; link retained work rather than duplicating it. [Boundary traces](#boundary-traces) distinguish observed behavior from the disabled-timer and switch-on decisions. (2026-12-17 18:53 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Define pipeline orchestration’s dispatch responsibility](https://github.com/paulananth/edgartools-platform/pull/2799) opened with scoped links, skill size, tracker, timestamps and whitespace checked. (2026-12-17 18:55 ET)
- [x] Learning → skill: [Execution ownership](../../../skills/pipeline-orchestration/SKILL.md#keep-execution-ownership-intact) separates disabling future dispatch from stopping or restarting active work; the retained prepare and recovery evidence supports that boundary. (2026-12-17 18:53 ET)

## Answer

Orchestration owns the schedule, pipeline dependency gates, dispatch and
start/stop policy for a qualified target. It takes scoped Data Operations
readiness, the frozen Rules and input identity, schedule requirements, and
authorized platform scope. It returns the reviewed timer state, dependency
order, lifecycle policy and scoped platform readback. The next owner is
explicit: Data Operations runs, recovers and verifies stored outcomes;
Bookkeeping retains run inputs and control state; Change Journal verifies
durable delivery and the producer owns retry of its committed intent.
AWS and Snowflake Operations applies the approved hosted deployment
and compute lifecycle change.

### Boundary traces

| Case | Boundary and retained evidence |
| --- | --- |
| Disabled schedule | Keep automatic dispatch off. Turning it off does not terminate work that already started. The [retained hosted preparation](../../hosted-load-aws/issues/01-run-the-hosted-load-on-aws.md#checklist) deployed the workflow and prepared its task with **no task started**. That shows preparation without dispatch, not a live disabled-timer readback. If an enabled state cannot be read back for the selected platform, leave timer qualification open. |
| Failed dependency | Block consumers until the required result is verified, not merely until a platform execution exits. The [dependency selector](../../../skills/data-operations/scripts/load_jobs.py#L228-L240) propagates a failed predecessor through its dependents. [Retained scheduler evidence](../../rebuild-priorities/issues/238-hosted-fresh-load.md) records tests for that block and for independent work under the scheduler's bounds. Operations owns recovery; an unrelated ready target keeps its own authorization. |
| Restart | The [retained same-run proof](47-bookkeeping-generic-verification.md#answer) reused the extract and finished the same frozen run with verified stored keys and exact Journal receipts; it did not prove all checks were skipped. Restore the dispatch boundary without creating a replacement run. Data Operations and Bookkeeping resume the scoped work; failed delivery returns only to the producer under the [Journal recovery boundary](49-change-journal-responsibility.md#retained-evidence). |
| Explicit switch-on | A prepared workflow or passing check does not enable a schedule. The [retained start path](../../hosted-load-aws/issues/11-the-load-starts-without-a-long-silent-wait.md) uses a separate explicit workflow execution. Verify intended timer state and obtain the operator's switch-on decision for the exact scope before enabling recurring dispatch. [Rule Activation Approval](../../../CONTEXT.md#language) is independently required for applicable Rules changes. No activation was performed or inferred. |

These traces define handoffs, not a new scheduler qualification. No timer,
load, provider call, AWS command, or activation ran. Access audit:
not applicable; no role, login, grant, credential, connection or audited
setting changed. At repository baseline `89ceb2df1` the installed entrypoint
and AWS reference matched; only the repository guidance changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
