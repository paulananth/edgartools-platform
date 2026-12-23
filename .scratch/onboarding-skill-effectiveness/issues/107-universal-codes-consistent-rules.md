# universal-codes: Reconcile shared rules

Type: task
Status: resolved
Priority: P2
Blocked by: 02, 14, 26, 106
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 2 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

Which local instructions conflict with or duplicate authoritative rules?

## Scope and evidence

Reconcile provider-request permission, authority and license checks, configuration-only changes and publication with the existing RDM and approval paths. A found list or draft proves no publication or switch-on.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-modeling: Reconcile shared rules](./14-data-modeling-consistent-rules.md); [data-quality: Reconcile shared rules](./26-data-quality-consistent-rules.md); [universal-codes: Define one responsibility](./106-universal-codes-responsibility.md)

## Acceptance checklist

- [x] Record the five shared-rule dispositions and their owners in the [answer](#answer). (2026-12-23 16:19 ET)
- [x] Trace the existing pin and the refused authority request in [the retained cases](#routine-and-blocked-paths); no new approval is inferred. (2026-12-23 16:19 ET)
- [x] Publish the decision in its scoped PR; verify frontmatter, changed links, the committed pin and consumer, tracker closure, local ET stamps and whitespace. (2026-12-23 16:19 ET)
- [x] Learning → skill: [Measure the file, then build](../../../skills/universal-codes/SKILL.md#measure-the-file-then-build) separates approval and publication from a draft and sends any rebuild code gap to engineering. (2026-12-23 16:19 ET)

## Answer

| Concern | Governing source and disposition |
| --- | --- |
| Provider request | [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) point to the operator's per-request permission in `CLAUDE.md`. Use retained evidence first; a refused request does not authorize a retry or alternate page. |
| Authority and license | [Provider registry](../../../skills/data-operations/PROVIDERS.md#how-to-use-it) keeps origin and rights; [RDM eligibility](../../../docs/specs/rdm/spec.md#11-what-may-be-in-rdm) excludes source samples and material that cannot be published. Restricted or unknown redistribution is not a reason to classify the part as personal; hand classification to Data Modeling. |
| Configuration-only changes | [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) govern configuration work. A required change to the rebuild script is an engineering handoff, not a config step or a reason to omit reproducible rebuild support. |
| RDM publication | [CODE-SETS](../../../skills/data-profiling/CODE-SETS.md) owns the draft, diff, exact operator approval and publication flow. A proposal or locally found list does not produce a published pin. Match the publish-generated digest to the canonical bytes. |
| Consuming Rules | Pin wiring belongs to the configuration owner. [Data Platform's activation guard](../../../skills/data-platform/SKILL.md#hard-stops) applies separately: an RDM approval, published artifact or config revision does not activate the consuming Rules. |

### Routine and blocked paths

- **Routine — published E.164 set:** The [finance authority registry](../../../arks/finance/destination/providers.finance.md#reference-sets-of-our-own) names the authority; the [published pin](../../../arks/finance/rules/reference/published/itu-e164-calling-codes/1/pin.json) matches its canonical bytes and the [phone fix](../../../arks/finance/sources/sec.company/quality.yaml) names that digest. A compatible consumer can use this configuration input without a new provider request or RDM publication. No activation is inferred.
- **Blocked — authority request refused:** The [country-code request record](../../source-parity/issues/38-one-iso-4217-currency-set.md) documents a refusal and no retry. The separately permitted request to another authority was a distinct decision, not an extension of the refused request. With no usable retained authority file, stop before drafting; an accessible page would still not establish redistribution rights.

Repository baseline `468334112`. No installed Universal Codes entrypoint was
available in either configured skills directory. The traces use committed
artifacts only. No request, draft, publication, pin edit, activation or access
change occurred; the access gate is not applicable to this guidance change.
