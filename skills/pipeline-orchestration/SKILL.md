---
name: pipeline-orchestration
description: Build and operate per-pipeline timers, dependency sequences and start/stop lifecycles on approved platforms. Use for scheduled data pipelines, efficient Step Functions and portable workflow deployment; route data preparation and recovery to their owning skills.
---

# Pipeline orchestration

Own when a qualified pipeline may start, which verified dependencies gate it,
and when dispatch stops. Take the runnable target and readiness evidence from
[Data Operations](../data-operations/SKILL.md#decisions-artifacts-and-handoffs),
the frozen Rules and input identity, schedule requirements and approved platform
scope. Return a reviewed timer, ordered dependency gates, bounded start/stop
policy and platform handoff. Keep the definition platform-neutral.

## Establish the runnable pipeline

Apply [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops)
for approval, Rules activation, provider requests and credentials, and
[Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops)
for configuration-only work and public evidence. Qualification and deployment
do not authorize a hosted run, provider request or timer switch-on.

Inspect the selected configuration, commands and deployed revision.
Route new sources to [Data Onboarding](../data-onboarding/SKILL.md) and
changed Rules to [Refining Rules](../refining-rules/SKILL.md). If the target
is not runnable, name the gap and owner; leave its timer disabled.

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

A disabled timer does not start new work and does not stop active work.
Hold a failed dependency's consumers pending verified recovery; unrelated
ready pipelines may proceed within their authorization. On restart hand
the original run and pins to Data Operations and Bookkeeping; do not reset
run state or replay delivery. Platform task status alone is not completion.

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

A source-sequence wiring check is an offline configuration check, not a due-work
selector or runtime readiness test. A load command processes a captured delivery;
it does not implement a universal timer or dispatcher. Discover actual support
before proposing rollout. Read [AWS execution](references/aws-execution.md) for
Step Functions and AWS lifecycle work.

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

Choose the lowest total cost meeting configured deadlines and correctness.
For resource/throughput decisions use
[compute economics](../production-support/references/compute-economics.md).
Use [production-support](../production-support/SKILL.md) for alerts, CPU/memory/log
analysis and holistic diagnosis. Monitoring and scheduling are ordinary platform
jobs; AI investigations run only on alerts or scheduled reviews, with bounds.

See [the ownership index](../data-platform/OWNERSHIP.md#the-contract) for
adjacent inputs, outputs and handoffs.
