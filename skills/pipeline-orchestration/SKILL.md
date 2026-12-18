---
name: pipeline-orchestration
description: Build and operate per-pipeline timers, dependency sequences and start/stop lifecycles on approved platforms. Use for scheduled data pipelines, efficient Step Functions and portable workflow deployment; route data preparation and recovery to their owning skills.
---

# Pipeline orchestration

Use for a recurring timer, dependency sequence or start/stop policy on a
qualified pipeline. Own dispatch, not source execution. Keep the policy
platform-neutral and take readiness from [Data Operations](../data-operations/SKILL.md#decisions-artifacts-and-handoffs).

## Start here: plan dispatch and lifecycle

Apply [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops)
and [Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops).
Qualification and deployment authorize no hosted run, provider request or
timer switch-on.

For existing work, [resume](#resume-dispatch) before replanning.

1. **Match inputs.** Use the verified target, frozen Rules and input identity,
   required dependencies, schedule and authorized platform scope. Route missing
   readiness to Data Operations, a new source to [Data Onboarding](../data-onboarding/SKILL.md)
   and changed Rules to [Refining Rules](../refining-rules/SKILL.md).
2. **Check dependency order.** Follow the [Data Operations invocation](../data-operations/HOSTED-LOADS.md#check-a-loads-prerequisites-without-loading-it-read-only).
   Run `python <data-operations skill>/scripts/load_jobs.py --list` to find
   configured names. Check the declared waits for missing names or cycles, then
   run `python <data-operations skill>/scripts/load_jobs.py --closure --subpipelines <names>`
   (comma-separated names). The `steps` JSON lists the selected work and its
   prerequisites in order. This is offline configuration, not readiness,
   a due-work decision or authority to start.
3. **Hand off a disabled plan.** Use [Configure before deployment](#configure-before-deployment)
   for timer state, dependency gates, start/stop conditions and exact rollback
   scope. If any required behavior lacks a supported path, name the blocker and
   keep the timer disabled. For a hosted handoff use the [AWS owner path](references/aws-execution.md).
4. **Verify and return the outcome.** Follow [Prove and operate](#prove-and-operate)
   for authorized lifecycle proof and readback. Hand the reviewed plan, checked
   lifecycle and gaps to the platform owner; send run recovery to Data Operations.

## Keep execution ownership intact

- [Data Operations](../data-operations/SKILL.md#decisions-artifacts-and-handoffs)
  runs and recovers the authorized source and verifies stored results.
- [Bookkeeping](../bookkeeping/SKILL.md#decisions-artifacts-and-handoffs)
  owns run admission, frozen inputs, leases, checkpoints and completion.
- [Change Journal](../change-journal/SKILL.md#decisions-artifacts-and-handoffs)
  verifies durable delivery; the producer recovers its own pending intent.
- [AWS and Snowflake Operations](../aws-snowflake-operations/SKILL.md) owns
  hosted deploy and compute lifecycle. Orchestration supplies the scoped
  timer/workflow policy and checks its platform readback.

A disabled timer prevents future dispatch; it does not stop active work.
Block failed dependencies' consumers until verified recovery. Platform task
status alone is not completion.

Use existing admission for overlap coalescing (at most one pending run) and
preserve in-flight pins. If unsupported, record the gap before enabling.
Do not build a second queue, ledger, checkpoint or shutdown protocol.

## Configure before deployment

Use the existing pipeline/configuration path where supported. Record the
following operational requirements there or in its operational record; this
list is not a new executable schema:

- Pipeline identity, owner, approved configuration/version and qualified worker
  command/image; immutable input references and completion verifier.
- Its own schedule, timezone, deadline, missed-trigger policy and enabled state.
  For business-day timing, name the business calendar and holiday behavior;
  a weekday cron alone does not implement a holiday calendar.
- Required dependencies, global/per-pipeline concurrency and overlap coalescing.
- Start/stop and bounded failure policy delegated to existing control; distinguish
  infrastructure launch retries from work retries so attempts do not multiply.
- Resource profile, budget, telemetry references and approved platform binding.
  Keep business rules/source names out of orchestration logic.
- Authorized deployment/removal scope, rollback target, retained evidence
  and the owner who verifies the resulting platform state.

## Resume dispatch

In the [shared Resume record](../data-platform/RESUME.md#the-record) or
existing task record, record workflow revision, dependency closure and
prerequisite evidence, platform, intended and observed timer state,
deployment readback, exact switch-on authority and next unchecked action with
its owner. Link run IDs, not copies of control state or receipts.

- **Reuse** matching proof. If deployment or timer state is uncertain, the
  platform owner reads it back before any retry.
- **Reopen** affected proof when definition, schedule, platform or
  prerequisites change. Preserve earlier evidence and frozen runs.
- **Block** on drift, missing evidence or missing authority. Never enable
  from stale approval. Route existing runs to [Data Operations](../data-operations/OPERATIONALIZE.md#resume-from-the-source-log)
  with their Bookkeeping pins; only the producer retries committed delivery.

## Prove and operate

1. Check wiring and worker contracts offline. Follow [Testing](../testing/SKILL.md)
   and obtain required scenario approval before implementing or running a new
   scenario. Reuse matching evidence; qualify changed behavior on bounded,
   disposable inputs and stores.
2. Verify start, duplicate triggers, dependency failure, restart and stop for
   the selected scope. Local Docker proof does not qualify hosted execution;
   use the hosted path only with authorization for that proof.
3. Check stop semantics on both the workflow and underlying compute. Disable
   future triggers first, then use supported owner/platform stop operations and
   confirm the scoped work actually stopped. Preserve durable recovery evidence.
4. For removal/recreation, inventory exactly the timer/workflow/compute bindings
   being removed and retained captures, stores, receipts and secrets. Obtain the
   applicable destructive-action approval. Recreate from committed configuration
   on the approved target and requalify.
5. Keep the timer disabled until the operator authorizes the exact switch-on.
   Report definition check, lifecycle readback, approval and active state
   separately. Neither platform completion nor delivery alone proves a load.

Choose the least cost that meets deadlines and correctness. See
[compute economics](../production-support/references/compute-economics.md)
for sizing and [Production Support](../production-support/SKILL.md)
for bounded alerts and diagnosis.

See [the ownership index](../data-platform/OWNERSHIP.md#the-contract) for
adjacent inputs, outputs and handoffs.
