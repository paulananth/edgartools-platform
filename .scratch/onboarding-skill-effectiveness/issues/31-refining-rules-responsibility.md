# refining-rules: Define one responsibility

Type: task
Status: resolved
Priority: P2
Blocked by: 01, 19, 25
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 1 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Measure and apply a revision to existing mappings, quality or matching while preserving the prior version and proof.

Inventory existing instructions against the neighboring owners: data-onboarding only for genuinely new parts; data-operations for execution. Reconcile the current index and references before moving any text.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-onboarding: Define one responsibility](./19-data-onboarding-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List decisions, inputs and outputs owned here using current repository evidence. [Decisions, artifacts and handoffs](../../../skills/mdm-engineering/REFINING-RULES.md#decisions-artifacts-and-handoffs) names the versioned revision, Mapping Documents and delimited before/after evidence. (2026-12-11 20:43 ET)
- [x] Assign each overlapping responsibility one authoritative owner and a named handoff. Reconciled the skill, skills index, Data Platform route and reciprocal ownership rows. (2026-12-11 20:43 ET)
- [x] Demonstrate the boundary on an existing-feed mapping, changed identifier rule and unchanged delivery. Linked the retained change, identifier evidence and replay under [Boundary walkthrough](#boundary-walkthrough). (2026-12-11 20:43 ET)
- [x] Preserve the explicit reciprocal onboarding route. The CI-failing `test_each_skill_says_when_to_use_the_other` and the nine command and flag checks in `test_rules_skill_commands.py` passed. (2026-12-12 13:32 ET)
- [x] Publish the scoped change and evidence in [Define the Refining Rules responsibility and handoffs](https://github.com/paulananth/edgartools-platform/pull/2611). All 219 scoped checks passed; affected links and the checklist guard passed. (2026-12-12 13:32 ET)
- [x] Learning → skill: [Decisions, artifacts and handoffs](../../../skills/mdm-engineering/REFINING-RULES.md#decisions-artifacts-and-handoffs) routes a change by what it changes: field mapping, Source Record Key, matching rule or no rule at all. Verified with the three retained cases. (2026-12-11 20:43 ET)

## Answer

Refining Rules owns the measured configuration revision for an existing
part or matching policy. It carries the checked Rules revision, affected
Mapping Documents and scoped evidence forward without discarding the prior
version or run proof. The [responsibility table](../../../skills/mdm-engineering/REFINING-RULES.md#decisions-artifacts-and-handoffs)
is authoritative; the [skills index](../../../skills/README.md) routes to
it and the [shared ownership index](../../../skills/data-platform/OWNERSHIP.md#the-contract)
records the handoffs. The repository entrypoint resolves to the MDM
Engineering procedure via symlink; at baseline `64306e597` its content
digest (`395a18bd…`) differed from the installed entrypoint (`3d096519…`).
The installed copy was not exercised or changed.

## Boundary walkthrough

| Case | Decision and retained evidence |
| --- | --- |
| New mapping within a configured part | The [SEC Company field change](https://github.com/paulananth/edgartools-platform/pull/2313) added field mappings, revised the contract version and regenerated the source and Company Mapping Documents. The Record Key stayed the same. Refining Rules owns this revision, not a second onboarding; a genuinely new part still goes to Data Onboarding. |
| Changed identifier rule | The [N-CEN adviser evidence](../../onboarding/sec.ncen/onboarding-log.md#part-2-advisers-and-their-links) distinguishes the new adviser part from the CRD matching behavior needed to join its Company records. The part is Data Onboarding's; the versioned matching refinement needs issuer and namespace evidence, record-movement proof and separate switch-on. The [existing Rules guard cases](../../../tests/unit/test_rules_change_guard.py) distinguish a revised rule version from a changed Source Record Key, which needs a new Dataset Contract code. |
| Unchanged delivery | The [retained Ownership replay](59-data-operations-generic-verification.md#answer) recorded zero new files or runs per target and identical stored results and receipts on the same store generation. Data Operations reuses applicable qualification; Refining Rules does not reopen without a changed rule requirement. |

This is a responsibility walkthrough using retained evidence. No new
qualification load, provider action, Rules change or activation was needed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
