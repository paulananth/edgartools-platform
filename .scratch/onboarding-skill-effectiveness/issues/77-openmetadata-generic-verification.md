# openmetadata: Specify generic verification

Type: task
Status: claimed
Priority: P2
Blocked by: 05, 71, 76, 98
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [openmetadata](../../../skills/openmetadata/SKILL.md)
Step: 5 of 6
Skill dependencies: data-catalog
Applicability: Conditional: OpenMetadata is the configured catalog destination.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: successful publication, a partial API failure, stale objects and an unchanged second publication.

Required observable proof: publish an invented connected example to the configured local instance, reconcile API readback, recover partial publication and prove metadata actions never start a data load. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/openmetadata/SKILL.md: Readback and reconciliation traps, Operator outcome report, Pipeline execution boundary. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-catalog: Specify generic verification](./71-data-catalog-generic-verification.md); [openmetadata: Make progress resumable](./76-openmetadata-resume.md)

Priority rationale: Conditional destination adapter consumes catalog expectations.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all four go ahead” for the [four scenarios](#approved-scenarios) on an isolated target. This approves the test design only. (2026-12-16 21:18 ET)
- [ ] Use the existing generic path to publish an invented connected example to the configured local instance, reconcile API readback, recover partial publication and prove metadata actions never start a data load.
- [ ] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Approved scenarios

Use one invented, connected Rules example with a reviewed expected inventory,
one asset, one quality definition, one Pipeline output edge and a separately
identified foreign-service sentinel. Use the normal Rules publisher and
read-only API reconciliation on a qualified isolated OpenMetadata deployment;
no source-specific runtime code. Bind every observation to that instance,
Rules revision and owned scope. Keep runtime execution stores untouched
except for read-only comparison of run or delivery evidence for the invented target.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Successful native publication, no source execution | An isolated catalog, the invented configuration, independent expected assets and edges, and baseline Bookkeeping and Change Journal observations. | Publish the fixture with the generic Rules path, then run read-only checks and named native GETs. | The asset, quality definition and directed output match by identity; a deliberately wrong expected association fails. No new run, work item or processed-file receipt exists for the fixture. |
| S2 — Recover an interrupted send | An approved real isolated target and a later fixture revision that requires two distinguishable writes. | The harness lets the first write reach OpenMetadata, then refuses one selected later request; read back before retrying, lift the fault, and reconcile the same revision. | The first change is stored, the second is not, and the CLI does not claim confirmation. Recovery confirms both without duplicates and without starting a load. |
| S3 — Retire only an owned object | The fixture's quality case and a foreign-service sentinel have both been independently confirmed. | Publish a reviewed fixture revision that retires only that case, then check native state. | The retired case is absent; the foreign object, still-planned identities and server-derived links for assets still held remain. |
| S4 — Unchanged second publication | A fully confirmed fixture revision, with exact native identities, associations and source execution evidence recorded. | Publish the identical revision and run the independent readback again. | The checked inventory and relationships are unchanged, there are no duplicate cases or links and no owned removals or new source execution. Allow HTTP requests that leave stored state unchanged. |

Approval covers the four scenarios on an isolated target only. It does not
authorize a deployment, credential change, catalog write or cleanup. Confirm
the exact fixture instance, plan and teardown scope before any state change.
Do not initialize, inject a failure into, or publish invented Rules to the
shared catalog.

## Capability gap and retained evidence

[Qualify an isolated OpenMetadata publication target](98-openmetadata-isolated-publication-proof.md)
is a prerequisite. The normal publisher reconciles a whole-root plan under the
fixed `edgartools-rules` service, writes shared vocabulary and removes omitted
owned objects. The configured operator instance is running; the supported
local lifecycle tool is for that one instance. No safe fixture write path
to it was demonstrated. No catalog request, test implementation or test
execution took place.

The [tracker PR](https://github.com/paulananth/edgartools-platform/pull/2784)
records the approval and makes the isolation prerequisite available to the
frontier. The verification ticket remains incomplete: live proof, stored
outcomes, final evidence publication and the reusable lesson are unchecked.

- [Data Catalog native verification](71-data-catalog-generic-verification.md#answer)
  confirmed named metadata and a wrong-expectation control read-only; it
  did not prove a new send, recovery, or repeat.
- [A publish removes a quality case that holds results](https://github.com/paulananth/edgartools-platform/pull/2738)
  records an HTTP 400 incident and an affected contract test; it is not
  a controlled live partial-send/recovery proof.
- [Approved exposure publication](../../snowflake-openmetadata-autoontology-connectivity-20261116/issues/03-publish-manifest-to-openmetadata.md)
  demonstrated retirement and a repeat in its manifest-owned path, not
  the generic Rules publisher.

Repository baseline `586c92a56`; the installed entrypoint and readback guide
differed and the local-server guide matched. No installed or repository skill,
role, credential, connection or access setting changed. The separate catalog
routing ticket retains ownership of the exact business-meaning moves.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
