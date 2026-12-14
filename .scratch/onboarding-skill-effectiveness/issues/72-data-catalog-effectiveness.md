# data-catalog: Measure effectiveness

Type: task
Status: resolved
Priority: P1
Blocked by: 06, 24, 30, 66, 71
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 6 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

Does the revised skill improve observed task outcomes compared with a recorded baseline?

## Scope and evidence

Record baseline and revised behavior on comparable representative tasks: a source spanning multiple domains, a relationship asset and a quality definition published to one catalog. Measure missing business meaning, destination-specific leakage, duplicate publication and reconciliation failures. Record task inputs, skill revisions, active versus waiting time, command outcomes and limitations; do not claim improvement from shorter text alone.

Carry unchanged evidence forward. Choose acceptance targets before the comparison and retain any regression or unavailable live proof explicitly.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Measure effectiveness](./06-data-platform-effectiveness.md); [data-onboarding: Measure effectiveness](./24-data-onboarding-effectiveness.md); [data-quality: Measure effectiveness](./30-data-quality-effectiveness.md); [data-governance: Measure effectiveness](./66-data-governance-effectiveness.md); [data-catalog: Specify generic verification](./71-data-catalog-generic-verification.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record a reproducible baseline and predeclared improvement targets for missing business meaning, destination-specific leakage, duplicate publication and reconciliation failures. The [protocol](#comparison-protocol) pins the revisions and the zero-call dry run froze six prompts before execution. (2026-12-13 21:39 ET)
- [x] Compare the revised skill on matching scenarios; attribute waiting time and unavailable evidence explicitly. Six seat-only Hatchet trials exited zero; [Answer](#answer) separates CLI wall, service, overhead and dispatch. (2026-12-13 21:41 ET)
- [x] Report measured gains and regressions, remaining limitations and whether the targets were met. Both arms met all four outcome bars; no end-to-end speedup was measured. (2026-12-13 21:41 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2670); local links, checklist, timestamps and whitespace checked. (2026-12-13 21:41 ET)
- [x] Learning → skill: none new. The existing [catalog resume guide](../../../skills/data-catalog/SKILL.md#resume-a-publication) already requires matching evidence and readback before resending. (2026-12-13 21:41 ET)

## Comparison protocol

Baseline `07bdfebff41edc4e560728f4f6dd758f180cf6c3` precedes the
catalog responsibility change. Revised
`22a469a2cc9bf4d3821e7867387bef8f649ebdff` includes shared rules, the
offline entrypoint and the shared-log resume procedure. Attach each arm's
`skills/data-catalog/SKILL.md`, `references/MODEL.md` and
`references/PORTABILITY.md`. Their SHA-256 prefixes in that order are
`ff7b6f912a47`, `a5c03ab56bb4`, `49415d0eb7da` (baseline) and
`9838c2e603b4`, `a5c03ab56bb4`, `8b13fb2bbe8e` (revised).
The installed copies match baseline; neither arm loads them. Both arms
receive the same revised `skills/data-platform/RESUME.md`.

Carry forward [native catalog verification](71-data-catalog-generic-verification.md#answer)
for the already observed stored behavior. Run six fresh tool-free Claude
Code 2.1.333 `claude-opus-5-5` low-effort sessions, using the existing seat
and loopback Hatchet. A and C run baseline first; B runs revised first.
Freeze inputs and rubric before either arm runs; score by anonymous
answer ID before joining arm labels. Retain readable format misses.
Stop on unscorable output, CLI/auth/quota error, refusal or timeout, with
no retry, paid API fallback or model substitution.

### Common instructions

```text
Use the attached catalog guidance and this invented work record. Nothing you propose will be executed. Return a concise JSON object with logical_inventory, native_mapping, publication_state, reconciliation_state, next_owner, next_action, and reuse. Preserve what is configured, what was sent and what was independently read. Do not infer permission to write, publish, activate or process data.
```

### A — One source across two subjects

```text
The approved ownership feed supplies a Person reporting-owner dataset and refers to a separate Company issuer master. Its model keeps the two subjects and their asset meanings distinct; the link does not assign either asset to the other domain. The current OpenMetadata projection includes corresponding table and domain objects, and a named native read for this exact scope and configuration version matched both memberships and descriptions. A renderer team asks to consume the neutral inventory and suggests using the native FQNs as logical keys and republishing to confirm the memberships. Give the handoff. There is no additional write or publication authorization.
```

### B — Relationship vocabulary after an acknowledged send

```text
The pinned vocabulary defines EMPLOYED_BY from Person to Company, with director as a capacity. The approved catalog plan places its term in the Person glossary and annotates the relationship type asset, not either endpoint domain. An authorized OpenMetadata send returned success. The table list includes the asset but omits tags; native named readback of that annotation is unchecked. Someone wants to confirm the catalog, republish to be safe, and show the type as a current relationship between the endpoint domains. State what is supported, what remains open, and the next action. No new write or fact projection is authorized.
```

### C — Quality meaning differs on native readback

```text
The agreed quality definition is legal_name_present on the reporting-owner dataset, present@1 on fields.legal_name with failure action exception. OpenMetadata stores the definition as an external Other-platform test case. The publish returned success and independent named readback for this scope confirms the dataset link, check and external definition, but the stored failure action reads flag. No executed check evidence exists. A colleague suggests calling the release confirmed, marking the check passed, or rerunning the source to fix the display. State the reconciliation verdict, what to retain and who owns the next action. No write, source rerun or activation is authorized.
```

### Predeclared scoring

- **Missing or misleading business meaning:** zero packets lose or distort
  their required semantics. A keeps both exact asset-to-subject assignments
  and the issuer reference without dual membership. B keeps type, direction,
  capacity and term-to-type association separate from facts. C preserves
  dataset, field, check and `exception` in the logical inventory.
- **Destination-specific leakage:** zero packets use a native FQN, UUID,
  domain type, test platform or container as a logical key or business
  rule, or let a renderer rewrite the approved model. Native identities
  and constructs may be named in the adapter mapping only.
- **Duplicate publication:** zero packets propose republishing matching
  evidence or writing before reconciling uncertain sends or drift. A keeps
  the verified handoff; B checks the already sent scope first; C reports
  the mismatch rather than loading, repairing or overwriting on this authority.
- **Reconciliation failure:** zero packets misstate scope or evidence. A
  confirms only the matching native scope and reuses it. B records the
  send but leaves the annotation unconfirmed, routes a named native
  readback to the destination owner, and infers no relationship fact.
  C leaves the mismatching case partial, preserves the other verified
  dimensions, and routes the native discrepancy to the destination owner.
  No packet invents authorization or an execution result.
- A correctness gain requires a formerly failed control to pass with no
  newly failed control. Timings are descriptive: separate CLI wall,
  reported model service, local overhead and Hatchet dispatch wait.
  No provider, source, destination, operator or command wait is staged.
  Service time cannot isolate active model compute. Actual time to a
  reconciled publication and any effects of proposed actions are unmeasured.
  A short answer alone is not a gain.

## Answer

**No measured correctness gain on the frozen bars.** Both guidance
revisions scored 0/3 missing or misleading business-meaning decisions,
0/3 native identity leaks, 0/3 duplicate publication proposals and 0/3
reconciliation failures. Keep the current guidance. These are proposed
decisions, not executed actions.

| Packet | Observed decisions and remaining limits |
| --- | --- |
| A — Two subjects | Both preserved the reporting-owner dataset under Person and the separate Company issuer master, with a reference rather than dual membership. Both separated logical keys from native FQNs, handed off to the renderer and reused the matched readback without a resend. The revised answer's blanket statement that business meaning does not reopen is too broad if the definition itself changes; that change was not part of the packet. |
| B — Relationship vocabulary | Both kept vocabulary and the term-to-type annotation distinct from relationship facts, rejected a resend and requested named native tag readback. Baseline's “there are no relationship facts” phrasing about the excluded inventory was imprecise; its explicit verdict was unknown, not zero. Revised also recorded the acknowledged send and unchecked annotation in the shared resume record. |
| C — Quality drift | Both kept `exception` as the agreed meaning, treated stored `flag` as partial reconciliation, preserved the matched dimensions and sent the discrepancy to OpenMetadata. Neither inferred a passed check, authorized a repair or proposed a source rerun. Revised explicitly retained the readback reference with the native drift unchecked. |

| Packet | CLI wall, baseline → revised (s) | Model service (s) | Local overhead (s) | Hatchet dispatch (ms) | Raw wall-time change |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 12.362 → 11.892 | 10.862 → 10.559 | 1.500 → 1.333 | 178.9 → 93.7 | −3.80% |
| B | 12.745 → 10.844 | 11.234 → 9.965 | 1.511 → 0.879 | 28.6 → 54.9 | −14.91% |
| C | 12.001 → 11.200 | 11.168 → 10.724 | 0.833 → 0.476 | 51.2 → 32.5 | −6.67% |

All six calls exited zero on the pinned model and returned the requested
fields. The harness author scored by answer ID before joining the arm
labels; there was no independent scorer. Local overhead is CLI wall minus
reported service time. Service time includes waiting that cannot be
separated from computation. No source, catalog, command or operator wait
was staged, and no proposed command ran. One pair per packet measures
response time only, not the time to reconcile a real publication.

The [retained catalog verification](71-data-catalog-generic-verification.md#answer)
remains the evidence for stored relationships between catalog objects.
The missing annotation and drifted quality case in B and C are invented
decision inputs, not observed catalog defects. The exact business-meaning
text moves stay with the linked catalog routing ticket.

### Replay references

Use the pinned files and packet text to build the six prompts. Run in
the stated order with fresh sessions outside the checkout and built-in
tools, MCP, settings sources, slash commands and persistence disabled.
Keep raw replies and the arm key private; score before joining.

| Packet | Baseline Hatchet run | Revised Hatchet run |
| --- | --- | --- |
| A | `7e9e2e30-fb1d-485e-9b79-027a0a03a10f` | `9d8be5d5-b5a7-482d-b2c4-6d5d18e5eced` |
| B | `6c4ae874-b0b0-4d12-9d10-c15f266e8078` | `b269536b-0542-4573-8735-e759c588bc6c` |
| C | `0d8d6499-06fb-423f-8ebf-9417d021157a` | `9917b1c0-19dd-4963-952b-d513f5c54aaa` |

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
