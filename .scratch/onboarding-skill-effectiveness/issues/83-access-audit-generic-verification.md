# access-audit: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 82
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [access-audit](../../../skills/access-audit/SKILL.md)
Step: 5 of 6
Skill dependencies: data-platform
Applicability: Review the skill or access changes being finalized; run only applicable read-only platform checks.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a restricted runtime role, a denied audit view and an overprivileged role detected without mutation.

Required observable proof: use a generic disposable-store role scenario to distinguish PASS, FAIL and NOT_TESTED while proving the audit performs no remediation. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/access-audit/SKILL.md: Hard stops, Objectives, The gate before finalising a skill role or login. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [access-audit: Make progress resumable](./82-access-audit-resume.md)

Priority rationale: Independent access evidence is cross-cutting; remediation is separate.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all three go ahead” for [S1–S3](#approved-scenarios), with changes confined to invented fixture permissions on a disposable PostgreSQL 16 server and a read-only audit. (2026-12-15 18:57 ET)
- [x] Use the existing generic path to distinguish PASS, FAIL and NOT_TESTED without remediation. The [disposable PostgreSQL proof](#answer) exercised the actual audit CLI with one restricted diagnostic login. (2026-12-15 19:03 ET)
- [x] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof. Independent role, membership and ACL reads stayed unchanged on all three audits; the false-PASS control failed as expected. (2026-12-15 19:03 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2714); focused integration tests, local links, checklist, timestamps and whitespace checked. (2026-12-15 19:03 ET)
- [x] Learning → skill: none new. The proof exercises [Access Audit's existing hard stops](../../../skills/access-audit/SKILL.md#hard-stops): unavailable evidence is not clean, and remediation stays with the operations owner. (2026-12-15 19:03 ET)

## Approved scenarios

Use the repository Access Audit skill at `78ac4f550`; its installed
entrypoint does not match the repository copy. Reuse the
[PostgreSQL 16 disposable server](../../../tests/support/pg16.py)
and [existing access audit integration harness](../../../tests/integration/test_access_audit_postgres.py).
Exercise the generic [audit CLI](../../../skills/access-audit/scripts/access_audit.py)
with `--platform postgres --json` and a fixture-only diagnostic connection.
Read the named controls, not the overall exit code, to distinguish
`PASS`, `NOT_TESTED` and `FAIL`; other controls can fail in the fixture.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Restricted runtime role | The disposable `data`, `control` and `config` stores have no application objects in `public`. Invented runtime and diagnostic logins have finite connection limits; the diagnostic login has only `pg_monitor` membership and no write grants or administrative flags. | Audit the stores using only the diagnostic login. | `IND.postgres`, `CST.postgres` and `SCH.postgres` pass for that fixture. Independent role and schema readback stays unchanged. This does not certify any other control or real runtime. |
| S2 — Denied schema evidence | On the same disposable fixture, its setup owner denies the diagnostic login connection to the existing `control` store; the diagnostic connection and remaining schema reads still work. | Verify the denial independently and repeat the same audit. | The `control` schema evidence is unavailable, not an empty schema; `SCH.postgres` is `NOT_TESTED` while independent controls with unchanged readable evidence retain their verdicts. The audit restores neither access nor privileges. |
| S3 — Overprivileged login detected | Restore the clean fixture's read scope, then have its setup owner add one invented non-platform login with superuser privilege, only on the disposable server. The audit still uses the restricted diagnostic login, never the new login. | Audit again; independently compare the selected role flags, memberships, grants and limits before and after each audit. | `LPR.postgres` fails and identifies the extra privileged login; the diagnostic login remains independent. The elevated privilege and other checked state are unchanged by the audit. The finding is a handoff, not a remediation or signed acceptance. |

Fixture setup is separate from the audit and may change only the invented
roles and permissions in the disposable server. Reuse the same collector
and grading path in all three cases; do not substitute fake verdicts.
Stop and report an observed gap if the generic path cannot produce the
required distinction. The approval covers only the disposable fixture and
its read-only audit. No shared-store, hosted, real account or access changes
are in scope.

## Answer

Use the existing [disposable server fixture](../../../tests/support/pg16.py)
and [integration harness](../../../tests/integration/test_access_audit_postgres.py).
The fixture owner provisions invented logins and permissions separately.
All three audits run `access_audit.py --platform postgres --json` with the
same restricted diagnostic login. Read the named control verdicts; the
fixture does not qualify unrelated controls.

| Scenario | Observed result |
| --- | --- |
| S1 — Restricted roles | `IND`, `CST`, `SCH` and `LPR` passed on the readable disposable stores. The diagnostic login was independent, the invented logins had limits, and there were no application objects in `public`. |
| S2 — Denied schema evidence | Independent PostgreSQL checks confirmed the diagnostic login could not connect to `control`. The audit reported `SCH` as `NOT_TESTED`: `control` had no available count while `data` and `config` each reported zero. `IND`, `CST` and `LPR` still passed. No access was restored by the audit. |
| S3 — Extra superuser | The fixture owner restored the diagnostic scope and seeded one extra superuser login. `LPR` failed and identified the fixture login; `IND` and `SCH` passed. The audit never signed in as the elevated login and left its privileges unchanged. |

Independent fixture-owner snapshots of role flags and limits, memberships,
database ACLs, and `public` and fixture schema objects and ACLs matched
before and after each audit. The fixture alone changed the grants between
scenarios. This verifies the selected stored state, not absence of every
possible kind of effect or a verdict about any shared or hosted store.

Loopback Hatchet run `cdc74254-0f36-44f4-a76e-f8645f2b8b4f` ran
`pytest -q tests/integration/test_access_audit_postgres.py`: **2 passed**
in 62.58 seconds. A separate private test-process control changed only
the unavailable `SCH` grade to `PASS`; the new test failed on
`assert 'PASS' == 'NOT_TESTED'`. The adapter and production code are
unchanged. No provider request, shared-store audit, real access change,
remediation or signed risk acceptance occurred. The closeout's access
gate is not applicable to fixture-only test code.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
