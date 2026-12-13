# data-governance: Specify generic verification

Type: task
Status: claimed
Priority: P1
Blocked by: 05, 17, 64
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-governance](../../../skills/data-governance/SKILL.md)
Step: 5 of 6
Skill dependencies: data-modeling
Applicability: Every source's governed outputs and lineage claims.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a governed input, a transient intermediate, a failed processing step and a trusted output.

Required observable proof: derive expected governed nodes and edges from configuration and compare destination readback, excluding plumbing and marking unverified outcomes. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-governance/SKILL.md: What is governed, Completion; LINEAGE.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [data-governance: Make progress resumable](./64-data-governance-resume.md)

Priority rationale: Governed output and lineage meaning precede catalog presentation.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [ ] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation.
- [ ] Use the existing generic path to derive expected governed nodes and edges from configuration and compare destination readback, excluding plumbing and marking unverified outcomes.
- [ ] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Proposed scenarios — awaiting approval

Use `origin/main` at `f2d488161`. The installed entrypoint differs from
the repository entrypoint; the installed lineage contract matches.
Use the repository versions and the generic catalog plan, publisher and
native readback. Derive the expected graph independently from the expanded
target, its read recipes, registered outputs and declared checks, not
from the catalog plan being checked.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Governed input | The [Company mastering target](../../../arks/finance/sources/sec.company/source.yaml) and [combine recipe](../../../arks/finance/sources/sec.company/combine-name-count-captured.yaml) bind the submissions feed and the [exchange ticker reference](../../../arks/finance/sources/sec.company/catalog.yaml). | Generate the configured plan and read its native step lineage at the destination. | Both exact inputs reach the first governed step that consumes them, with the correct direction. The target summary Pipeline has no edge. A plan or stored edge does not claim that processing ran. |
| S2 — Transient intermediate | The same Company target passes main and ticker read results into combine and declares a prepared Company dataset for mastering. | Compare step and table identities, edges and dependencies with the native graph. | The temporary read outputs are not additional input assets, and ordinary read or bookkeeping plumbing does not become a steward step. Preserve the real source/reference links, the failable combine, prepare and merge path, and the prepared dataset's producer and consumer. |
| S3 — Failed processing step | The [invented Ownership fixture](../../../tests/integration/test_ownership_target_postgres.py) and its [retained landing failure](./59-data-operations-generic-verification.md#answer) distinguish verified owner and transaction effects from unlanded holdings and missing processed-file receipts. | Compare the stable configured Silver lineage with native readback and the failed attempt's own run and destination evidence. | The holding step stays on the configured path. Its output is not claimed verified for this attempt just because the shared Silver table and lineage exist; the holdings and processed-file receipts remain unverified. Earlier verified effects remain attributed to the same run. |
| S4 — Trusted output | The same frozen Ownership run later finishes with independently verified holdings and exact processed-file receipts. | Compare completion evidence with the configured Silver and Change Journal output edges and the destination's native metadata. | The same run supports the holdings it actually landed and the files it recorded. Its configured output graph does not become a different graph at completion, and the Journal recording task is not added as a lineage step. Report the metadata and execution confirmations separately. |

Compare directed endpoint identities, not just counts or a successful
publish. As a negative control, compare against an intentionally reversed
expected input edge and require a mismatch without writing a bad edge.
Reuse retained run evidence only for matching scope and identities.
If current native readback is unavailable, use only a dedicated disposable
OpenMetadata instance and bounded configuration; otherwise record the
gap rather than substituting a fake API. If refreshed run evidence is
needed, limit it to the existing invented fixture and disposable stores.
No provider requests, shared-store writes, resets, hosted actions or
changes to runtime, live Rules or existing catalog assets are in scope.
Do not implement or execute these scenarios until the operator approves
them.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
