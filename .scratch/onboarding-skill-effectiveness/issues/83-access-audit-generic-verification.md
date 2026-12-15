# access-audit: Specify generic verification

Type: task
Status: claimed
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

- [ ] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation.
- [ ] Use the existing generic path to use a generic disposable-store role scenario to distinguish PASS, FAIL and NOT_TESTED while proving the audit performs no remediation.
- [ ] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof.
- [ ] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md.
- [ ] Learning → skill: name the verified reusable lesson and its owning skill section, or record none.

## Proposed scenarios — awaiting approval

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
required distinction. No shared-store, hosted, real account or access
changes are in scope. Do not write or run the scenario tests before the
operator approves them.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
