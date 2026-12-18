# mdm-engineering: Specify generic verification

Type: task
Status: resolved
Priority: P2
Blocked by: 05, 17, 40
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [mdm-engineering](../../../skills/mdm-engineering/SKILL.md)
Step: 5 of 6
Skill dependencies: data-modeling
Applicability: Conditional: choose mastering proof or investigate a demonstrated engine or storage gap; configuration remains the default.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a conflicting identifier, a relationship with a missing endpoint and a merge retry after interruption.

Required observable proof: use shared PostgreSQL scenarios to assert no false merge, deferred unresolved links and idempotent retries; qualify other engines only when affected. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/mdm-engineering/SKILL.md: Hard stops, Choose the cheapest proof, Independent installed qualification. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [mdm-engineering: Make progress resumable](./40-mdm-engineering-resume.md)

Priority rationale: Conditional mastering proof or demonstrated engine gap.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all three go ahead” for [S1–S3](#approved-scenarios) on disposable PostgreSQL only. (2026-12-18 07:44 ET)
- [x] Use the existing generic path to use shared PostgreSQL scenarios to assert no false merge, deferred unresolved links and idempotent retries; qualify other engines only when affected. All four invocations of the three approved cases passed through the PostgreSQL-only adapter runner; no other adapter was exercised. (2026-12-18 07:46 ET)
- [x] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof. [Answer](#answer) separates durable reads, the calculated edge and the uninterrupted comparison. (2026-12-18 07:46 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Verify MDM identity, endpoint waiting and rollback on PostgreSQL](https://github.com/paulananth/edgartools-platform/pull/2824) contains the scoped tests and four passing invocations; tracker links, checklist, timestamps and whitespace passed. (2026-12-18 07:48 ET)
- [x] Learning → skill: none. The valid control, single injected fault and durable readback verify the existing [qualification rule](../../../skills/mdm-engineering/SKILL.md#independent-installed-qualification); no skill or runtime change is needed. (2026-12-18 07:46 ET)

## Approved scenarios

Use invented records, the configured matching and relationship rules, and
the existing [adapter runner](../../../scripts/dev/adapter_test.sh) against
disposable PostgreSQL with its restricted runtime role. Select only the
three cases below. No shared or hosted store, provider request, live Rules
change, switch-on or source-specific engine implementation is in scope.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Conflicting identifiers do not falsely merge | Two separate invented Security masters, each holding one of the incoming record's identifiers, and a configured first-match rule that withholds the conflicting value. | Run the normal merge with the record carrying both identifiers. | Read back both living masters and the record's binding to the configured first holder. The conflicting value is withheld, not transferred; the original holder retains it and no consolidation or third master occurs. See [the conflicting-value adapter case](../../../tests/storage_adapters/test_mastering.py#L128-L146). |
| S2 — Missing relationship endpoint defers rather than inventing a link | A persisted invented relationship claim with a mastered source and an unmastered target; the claim supplies a start date. | Calculate the supported relationship projection, then master the exact target and calculate again. | Before arrival the claim remains backed by stored input, the projection contains no edge and reports `unresolved_endpoint`; afterward it returns one correctly directed, typed edge with the original start and no pending endpoint. Distinguish the projection from published relationship rows. See [the endpoint-arrival adapter case](../../../tests/storage_adapters/test_mastering.py#L582-L615). |
| S3 — Interrupted merge rolls back and retries once | Invented persisted inputs eligible for cross-reference completion and a control where the same valid input succeeds without interruption. | Inject one failure during waiting-record release after staging the match evidence and lookup key; remove it, retry the same input, then repeat unchanged. | Read back original durable state after failure, one retained result after retry, and no duplicate key, evidence or effect on the final repeat. The fault supplies no asserted outcome. See [the interrupted-release adapter case](../../../tests/storage_adapters/test_mastering.py#L911-L945). |

Reuse these tests and their shared fixtures; extend only an assertion the
approved cases still need and only through the existing harness. For a
capability gap, record the exact failing assertion and route it separately.
Report the revision, pinned cohort, engine and durable readback separately
from projected links and test counters. This is a PostgreSQL behavior proof,
not installed-runtime qualification or parity on another database.

### Evidence before approval

[MDM Engineering's ownership decision](37-mdm-engineering-responsibility.md#answer)
points to related tests without claiming they ran. [Data Modeling's approved
proof](17-data-modeling-generic-verification.md#answer) verified related
identity and relationship semantics, not this transactional interruption
or the endpoint arrival transition. Repository baseline `47e5ed2e3`; the
installed MDM entrypoint differed or was unavailable. No scenario code was
written and no engine, database, provider, or Hatchet task ran.

## Answer

| Approved scenario | What the disposable PostgreSQL proof observed |
| --- | --- |
| Conflicting identifiers | The same two masters remained live with no merge decision. The incoming record bound to the first configured holder; the second holder kept its identifier, which was withheld on the new binding. |
| Missing endpoint | The source was already mastered, the target had no binding, and calculation over stored claims returned no edge and one `unresolved_endpoint`. After the target was mastered, it returned one directed edge with the original start and exact assertion reference. A later revision kept that start. This is a projection, not publication of relationship rows. |
| Interrupted merge and replay | The uninterrupted control committed one pair. The rejected attempt saw staged evidence and its key, then left the prior record and key state unchanged. Retrying the same pair committed one result. Reading after rollback of the next transaction still found the saved evidence and single key; an unchanged repeat reported zero changed records and left both unchanged. |

The final scoped `ADAPTER_ENGINES=postgresql` run of
`scripts/dev/adapter_test.sh` selected the three linked test nodes;
the interrupted-release node runs a control and an interrupted case.
**4 passed in 5.04 s** with PostgreSQL 16 on the configured local Docker
engine; zero disposable adapter containers remained. The assembled Company
and Security policy files matched their tracked inputs. No local Hatchet
container was running; the adapter runner ran directly.

This verifies shared checkout behavior under restricted disposable roles,
not the installed bundle, another adapter, a hosted environment, or Rules
activation. No shared store or permanent access setting changed; the
test-only principals were disposed with the fixture. No independent access
audit PASS is claimed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
