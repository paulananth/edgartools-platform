# mdm-engineering: Make the entrypoint executable

Type: task
Status: resolved
Priority: P2
Blocked by: 03, 15, 38
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [mdm-engineering](../../../skills/mdm-engineering/SKILL.md)
Step: 3 of 6
Skill dependencies: data-modeling
Applicability: Conditional: choose mastering proof or investigate a demonstrated engine or storage gap; configuration remains the default.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: the precise behavior claim, existing merge rules, engine capabilities and affected store targets. Outputs: the smallest sufficient proof, or a separately scoped capability-gap ticket with a failing behavior example. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/mdm-engineering/SKILL.md: Hard stops, Choose the cheapest proof, Independent installed qualification. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-modeling: Make the entrypoint executable](./15-data-modeling-entrypoint.md); [mdm-engineering: Reconcile shared rules](./38-mdm-engineering-consistent-rules.md)

Priority rationale: Conditional mastering proof or demonstrated engine gap.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint that consumes the precise behavior claim, existing merge rules, engine capabilities and affected store targets and yields the smallest sufficient proof, or a separately scoped capability-gap ticket with a failing behavior example. Verified by document review of [Start here: choose the proof](../../../skills/mdm-engineering/SKILL.md#start-here-choose-the-proof) against the Trace below; no store, engine or source was run. (2026-12-04 06:15 ET)
- [x] Verify referenced paths and supported commands; retain mandatory stops and discoverability of optional detail. Verified: every local link and anchor in `skills/mdm-engineering/SKILL.md` and `references/retire-redundant-tests.md` resolves (no-import check); `context`, `rules check` and `mdm steward split` match the parsers in `edgar_warehouse/context.py`, `edgar_warehouse/rules/cli.py` and `edgar_warehouse/mdm/cli.py`; `scripts/dev/adapter_test.sh` exists; Hard stops stay before the entrypoint. The `rules record-proof` and `rules pending` commands the proof table cited are not in the CLI and were removed from it. (2026-12-04 06:15 ET)
- [x] Walk one applicable example to its handoff without loading unrelated references or repeating another skill's procedure. Verified by the reading trace under [Trace](#trace); a document trace, not a run. (2026-12-04 06:15 ET)
- [x] Publish the scoped entrypoint change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [MDM Engineering — Route engineering claims to the smallest proof](https://github.com/paulananth/edgartools-platform/pull/2400) is merged. Current offline help, linked sections, adapter shell syntax, checklist, timestamps and whitespace checked. (2026-12-15 20:33 ET)
- [ ] ~~Implement carry-forward proof recording~~ deferred to [Record carried-forward MDM proof](../../record-carried-proof/issues/01-record-carried-proof.md): the ticket records the unsupported CLI invocation and acceptance criteria. Use the applicable proof in the meantime.
- [x] Learning → skill: [Choose the cheapest proof](../../../skills/mdm-engineering/SKILL.md#choose-the-cheapest-proof) routes carry-forward to the applicable proof until a recording operation exists; checked against the Rules CLI registrations. (2026-12-04 06:15 ET)

## Trace

A reading of the entrypoint, not a run. Example: a claim that one identifier binds records of one kind the same way on every engine, where the SQL Server Express lookup for it is refused.

1. Claim, one sentence: the identifier binds the same records on PostgreSQL, MySQL and SQL Server Express.
2. Rules: `bezalel context <kind> <identifier>` shows the current answer; `bezalel rules check` checks configuration offline. The identifier is already in the kind's Identifier Contract, so the matching rule is configured. The refusal is in the engine, not the configuration, so the path continues.
3. Gap: the `mssql` (SQL Server Express) lookup refuses the identifier. The reproducible case is that lookup, and the assertion it breaks is that the answer matches the other engines. Without that case the path stops with no code change. A gap the change does not fix becomes its own capability-gap ticket with that case.
4. Proof: the row "A storage adapter or a change claimed to work across databases" in Choose the cheapest proof, run as `ADAPTER_ENGINES="postgresql mysql mssql" bash scripts/dev/adapter_test.sh <tests>`, the engine names `tests/storage_adapters/conftest.py` accepts (the script's default is `postgresql mysql` alone). The seek required by No table scans is part of the test.
5. Handoff: the adapter change and its test counts go back to the caller. Any migration goes under Migrations. Hard stops still apply: the approval, provider access and switch-on belong to their owners.

Not opened: Data Profiling, Data Onboarding, Refining Rules and the other references. Stops at the handoff.

## Answer

The [entrypoint](../../../skills/mdm-engineering/SKILL.md#start-here-choose-the-proof) keeps Hard stops mandatory and routes the behavior claim, merge rules, engine and store to the smallest applicable proof or a capability-gap handoff.

## Verification

The entrypoint implementation is present on baseline `91251eee3`. The
installed MDM Engineering entrypoint differs from the repository one; the
repository CLI and guidance are the ones checked here.

- The original implementation recorded 188 documentation checks.
- With networking denied, the current `bezalel` console target accepted
  help for `context`, `rules check` and `mdm steward split`. The Rules
  parser refused `record-proof` as an invalid choice. These calls perform
  no lookup, configuration check, split or proof run.
- `bash -n scripts/dev/adapter_test.sh` and the scoped documentation,
  checklist, timestamp and whitespace checks passed. No adapter test
  or store was started. Hatchet's local service refused the worker
  connection, so the offline checks ran directly.
- Access audit gate: not applicable. No role, login, grant, credential,
  connection or audited setting changed.

**Incomplete:** [Record carried-forward MDM proof](../../record-carried-proof/issues/01-record-carried-proof.md)
still owns the unchecked implementation. Retain the merged PR evidence
and use the applicable proof for the Rules version; do not treat a PR
as a registered proof. The entrypoint is available, but there is no
closed decision to index while that checklist item is open.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
