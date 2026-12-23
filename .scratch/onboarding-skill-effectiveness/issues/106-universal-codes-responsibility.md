# universal-codes: Define one responsibility

Type: task
Status: resolved
Priority: P2
Blocked by: 01, 13, 25
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [universal-codes](../../../skills/universal-codes/SKILL.md)
Step: 1 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Conditional: a rule needs an authority-maintained code set or a different published pin.

## Question

Which decisions and artifacts belong here, and which go to another owner?

## Scope and evidence

Trace discovery of an already-held standard and a proposed new set. Separate authority, duplicate recognition and the RDM pin from source-derived code lists, business modeling, and the rule that consumes it.

Use the repository skill and record the installed copy’s provenance. This ticket grants no authority to act on a live environment.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-modeling: Define one responsibility](./13-data-modeling-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md)

## Acceptance checklist

- [x] Inventory the inputs, outputs and handoffs against [Universal Codes](../../../skills/universal-codes/SKILL.md), [RDM eligibility](../../../docs/specs/rdm/spec.md#11-what-may-be-in-rdm) and the [draft and approval procedure](../../../skills/data-profiling/CODE-SETS.md). (2026-12-22 22:13 ET)
- [x] Trace an already-held standard and a proposed new set using the [retained examples](#boundary-traces), without inferring provider, publication or rule approval. (2026-12-22 22:13 ET)
- [x] Publish the scoped evidence in the responsibility PR; verify skill frontmatter, local links, the two committed pins, tracker's checklist and timestamps, and whitespace. (2026-12-22 22:13 ET)
- [x] Learning → skill: [Is it held?](../../../skills/universal-codes/SKILL.md#is-it-held) distinguishes an alias from a changed authority release. An alias reuses the held set and pin; a changed release needs a version, not a second set. (2026-12-22 22:13 ET)

## Answer

Universal Codes resolves a standard to its issuer and one RDM code set.
Inputs are the requested standard, held sets and retained authority evidence.
The output is the existing published set/version/pin or a proposal with
provenance and the evidence needed for approval. Data Modeling decides a
source part's class and which field uses the set. Data Quality defines the
check or fix. Data Onboarding or Refining Rules applies the pin in the new
or live feed's configuration, respectively.

### Boundary traces

| Case | Decision and handoff |
| --- | --- |
| Already held: E.164 country calling codes | The [publisher record](../../../skills/data-operations/PROVIDERS.md#reference-sets-of-our-own) identifies the authority. The [published pin](../../../arks/finance/rules/reference/published/itu-e164-calling-codes/1/pin.json), [Finance pin registry](../../../arks/finance/rules/merge/reference-pins.finance.yaml) and [consumer configuration](../../../arks/finance/sources/sec.company/quality.yaml) name the same code set and digest. A request under another name reuses it. Which phone record can be fixed is a separate quality decision. |
| Proposed new set: ISO 4217 currency authority | The [retained currency decision](../../source-parity/issues/38-one-iso-4217-currency-set.md) distinguishes the list issued by the maintenance agency from the subset that happened to appear in a filing. Its [published pin](../../../arks/finance/rules/reference/published/iso-4217-currencies/1/pin.json) is the result of approval and publication, not evidence that a different proposed standard or downstream rule is approved. A source list without authority evidence belongs back with Profiling and Modeling, not in public RDM. |

Traced repository baseline `4cdf4cdd5`. No installed entrypoint was available
through `skill://`, the agents skill directory or the Claude skill directory.
No provider request, RDM write, rule activation or access change was made.
Access Audit is not applicable: this changes guidance only.
