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
policy and platform handoff. Keep the definition platform-neutral; AWS is the
hosted implementation and local Docker is a portability proof. Qualification
or deployment is not permission to enable a timer or run a source.

## Establish the runnable pipeline

Inspect the pipeline's checked configuration, commands and deployed revision.
For new source work use [Data Onboarding](../data-onboarding/SKILL.md); for
changed rules use [Refining Rules](../refining-rules/SKILL.md). Schedule only
when the selected target is runnable and required qualification and
[approval gates](../data-platform/SKILL.md#hard-stops) are met. Captured inputs
do not authorize acquisition.

Name unsupported behavior and its owner before enabling a timer. Route
engine or store gaps to [MDM Engineering](../mdm-engineering/SKILL.md) or
[Data Platform](../data-platform/SKILL.md); do not invent commands.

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
- Scoped deployment/removal inventory, authorization and retained durable assets.

A source-sequence wiring check is an offline configuration check, not a due-work
selector or runtime readiness test. A load command processes a captured delivery;
it does not implement a universal timer or dispatcher. Discover actual support
before proposing rollout. Read [AWS execution](references/aws-execution.md) for
Step Functions and AWS lifecycle work.

## Prove and operate

1. Validate configuration references, acyclic dependency order and runnable
   worker contracts. Test the selected platform definition offline where possible.
2. Prove the same frozen configuration and retained input on local Docker and
   AWS through their supported interfaces: start, verified completion, duplicate
   trigger, affected failure isolation, bounded retry, stop and unchanged replay.
   Reuse applicable evidence; do not claim an unrun platform is qualified.
3. Check stop semantics on both the workflow and underlying compute. Disable
   future triggers first, then use supported owner/platform stop operations and
   confirm the scoped work actually stopped. Preserve durable recovery evidence.
4. For removal/recreation, inventory exactly the timer/workflow/compute bindings
   being removed and retained captures, stores, receipts and secrets. Obtain the
   applicable destructive-action approval. Recreate from committed configuration
   on the approved target and requalify.
5. Keep the timer disabled until the operator authorizes switch-on for that
   exact pipeline and schedule. Report configuration, qualification, approval,
   and active state separately. Rules activation has its own approval gate.

Choose the lowest total cost meeting configured deadlines and correctness.
For resource/throughput decisions use
[compute economics](../production-support/references/compute-economics.md).
Use [production-support](../production-support/SKILL.md) for alerts, CPU/memory/log
analysis and holistic diagnosis. Monitoring and scheduling are ordinary platform
jobs; AI investigations run only on alerts or scheduled reviews, with bounds.

See [the ownership index](../data-platform/OWNERSHIP.md#the-contract) for
adjacent inputs, outputs and handoffs.
