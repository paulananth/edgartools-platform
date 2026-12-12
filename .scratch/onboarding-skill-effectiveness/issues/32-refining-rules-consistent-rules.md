# refining-rules: Reconcile shared rules

Type: task
Status: resolved
Priority: P2
Blocked by: 02, 20, 26, 31
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 2 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: a measured rules delta, regenerated Mapping Documents and the exact revised version's proof.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-onboarding: Reconcile shared rules](./20-data-onboarding-consistent-rules.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md); [refining-rules: Define one responsibility](./31-refining-rules-responsibility.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory each duplicated or conflicting instruction with its authoritative source and proposed disposition. See [Inventory](#inventory). (2026-12-12 14:01 ET)
- [x] Align the local phase with the shared rule decision while preserving explicit operator boundaries. Recorded in [Hard stops](../../../skills/mdm-engineering/REFINING-RULES.md#hard-stops) and [check and load](../../../skills/mdm-engineering/REFINING-RULES.md#check-and-load). (2026-12-12 14:01 ET)
- [x] Trace a routine path and a blocked path; confirm no new approval, provider access or switch-on authority was inferred. See [Traces](#traces). (2026-12-12 14:01 ET)
- [x] Publish the scoped change and evidence in [Reconcile Refining Rules with shared approval and proof gates](https://github.com/paulananth/edgartools-platform/pull/2614). All 216 scoped Hatchet checks passed, as did affected links, checklist and whitespace checks. (2026-12-12 14:02 ET)
- [x] Learning → skill: [check and load](../../../skills/mdm-engineering/REFINING-RULES.md#check-and-load) separates checked configuration, proof for the exact revision, and operational handoff from switch-on. Verified by the two document traces. (2026-12-12 14:01 ET)

## Answer

Refining Rules owns the measured Rules delta, affected Mapping Documents and
evidence for the exact revised version. Shared access and approval rules
stay in their established homes; Refining Rules neither issues authority
nor reports another phase complete. The repository entrypoint resolves to
the MDM Engineering procedure. At baseline `f75b2d0e8` its SHA-256 began
`d903eef0`; the installed copy began `3d096519` and was not modified.

## Inventory

| Concern | Conflict or duplication | Authority and disposition |
| --- | --- | --- |
| Approval and steward review | Workbook regeneration read like a second approval; the quality table assigned an exception before deciding it. | [Mapping Document review](../../../skills/data-onboarding/SKILL.md#metadata-the-mapping-document-and-the-data-catalog) records agreement after review under the standing rule. [Data Quality decide](../../../skills/data-quality/SKILL.md#decide-the-table-decides-ask-only-what-it-cannot) governs each fix and failure disposition. Route a genuinely new model decision to its owner. |
| Activation | An instruction to switch on, and an example to edit `automatic_rules`, could turn proof into implied consent. | [Rule Activation Approval](../../../CONTEXT.md#language) and [A new matching rule](../../../skills/data-onboarding/LOAD.md#a-new-matching-rule) require the exact proven version and separate operator consent. A draft stays in steward review without that gate. |
| Provider access, secrets and public evidence | The provider row and example implied default permission; “never read a secret” contradicted configured access. | [CLAUDE.md](../../../CLAUDE.md), “Commits, PRs and secrets”, governs. Use retained files by default, require permission per request, and direct missing credentials to private configuration. |
| Configuration only | Unsupported checks and readers named code but not its separate scope or owner. | [Data Platform custom parsing](../../../skills/data-platform/SKILL.md#6-custom-parsing), Data Quality and MDM Engineering own the respective gaps. Record the demonstrated gap; this workflow does not authorize code. |
| Local proof and scenario approval | Proof instructions were repeated with no exact scope, and the planted quality control could be mistaken for scenario approval. | [Configured proof](../../../skills/data-onboarding/LOAD.md#prove-the-configured-path) owns the Given–When–Then gate and disposable path. [Data Operations](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs) owns load and independent readback; Refining Rules passes the pinned revision and expected effects. |
| Completion | A checked configuration, changed processing identity or completed proof could read as permission to reprocess or report activation. | [CLAUDE.md](../../../CLAUDE.md), “Task checklists”, and the [Data Operations handoff](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs) govern. Keep each earlier run's version and proof; distinguish checked, proved and handed off from activation, hosted load and publication. |

## Traces

- **Routine:** A reviewed field mapping changes no Record Key or matching
  rule. From retained inputs, record the Mapping Document agreement as given,
  change configuration and regenerate affected workbooks. Link the exact
  revised Rules, pins and stored before/after comparison when Data Operations
  returns the authorized disposable proof. The [retained Company mapping
  change](https://github.com/paulananth/edgartools-platform/pull/2313) shows
  the configuration and Mapping Document boundary; it does not serve as a
  proof for a different revision.
- **Blocked:** A proposed rule requires an unverified identifier meaning
  and the only remaining evidence would require a provider request. Use
  retained evidence first; without permission for that request, name the
  blocker. A missing proof or exact-version switch-on consent keeps the
  candidate off even if a mapping was reviewed. Missing credentials, if
  needed, are set by the operator outside the chat.

These are document traces, not new scenario tests, loads, access requests,
code changes or activation. No operator decision is unresolved within this
audit; an actual switch-on keeps its independent gate.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
