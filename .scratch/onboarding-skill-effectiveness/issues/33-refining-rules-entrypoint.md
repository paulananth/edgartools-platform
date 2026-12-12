# refining-rules: Make the entrypoint executable

Type: task
Status: resolved
Priority: P2
Blocked by: 03, 21, 27, 32
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 3 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: current rules, applicable findings, changed requirements and pinned captured inputs. Outputs: a measured rules delta, regenerated Mapping Documents and the exact revised version's proof. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-onboarding: Make the entrypoint executable](./21-data-onboarding-entrypoint.md); [data-quality: Make the entrypoint executable](./27-data-quality-entrypoint.md); [refining-rules: Reconcile shared rules](./32-refining-rules-consistent-rules.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint that consumes current rules, applicable findings, changed requirements and pinned captured inputs and yields a measured rules delta, regenerated Mapping Documents and the exact revised version's proof. See [Start here](../../../skills/mdm-engineering/REFINING-RULES.md#start-here-refine-one-configured-part). (2026-12-12 14:43 ET)
- [x] Verify referenced paths and supported commands; retain mandatory stops and discoverability of optional detail. The scoped Hatchet checks, CLI commands and local links passed. (2026-12-12 14:43 ET)
- [x] Walk one applicable example to its handoff without loading unrelated references or repeating another skill's procedure. The [retained walkthrough](#retained-walkthrough) names the Silver mapping, Bookkeeping target handoff, Data Operations proof, and its limits. (2026-12-12 14:43 ET)
- [x] Publish the scoped change and evidence in [Give Refining Rules a scoped executable entrypoint](https://github.com/paulananth/edgartools-platform/pull/2618). After rebasing on the merged pack-lists change, 215 scoped Hatchet checks and both offline `sec.filing` commands passed, with the Markdown links and checklist verified. (2026-12-12 15:58 ET)
- [x] Learning → skill: [Start here](../../../skills/mdm-engineering/REFINING-RULES.md#start-here-refine-one-configured-part) sends a checked live revision to proof with its retained baseline, pins, expected delta and the proper owner. Route by the change, not by the whole feed. (2026-12-12 14:43 ET)

## Answer

[Start here](../../../skills/mdm-engineering/REFINING-RULES.md#start-here-refine-one-configured-part)
pins the baseline, chooses one change mode, checks the revision, and hands
proof to Data Operations. Mandatory stops precede the route. Syntax, drift,
quality, matching and catalog references open only if the change needs them.
The installed entrypoint and repository symlink resolve to different content:
at baseline `f77ede4af` their SHA-256 prefixes were `3d096519` and `6b291600`
respectively. The repository's shared procedure is the only skill file
changed; no second entrypoint or runtime command is introduced.

## Retained walkthrough

The [insider filing revision](https://github.com/paulananth/edgartools-platform/pull/2536)
extended an existing Silver filing part, not the MDM identity model. Its
[retained decision and proof](../../filing-source/02-insider-filing-headers.md#parts)
record the requirement to fill missing filing rows from captured headers.
Take the mapping branch: keep the existing `report_filing` grain, revise
the reader and spec, and hand the new target's execution configuration to
Bookkeeping. The merged patch includes the regenerated `sec.filing`
Mapping Document. No new provider acquisition, quality disposition or
matching-rule switch-on is needed for this walkthrough.

On the current checkout, `edgar-warehouse rules check --source sec.filing`
reported `ok`, and `edgar-warehouse rules mapdoc check --only sec.filing`
exited zero. These checks read configuration and the committed workbook;
they do not qualify data for this checkout.

Hand Data Operations the checked revision, `insider` target, retained capture
references and expected filing rows. The retained disposable proof reports
5,924 landed rows, including all 3,755 missing filings represented in that
local scope, and zero new documents on replay. Cite that evidence only for
the recorded run and scope. The public record does not establish exact
capture and Rules pins for reuse on another revision, and its hosted
readback remains open. This walkthrough did not repeat the load.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
