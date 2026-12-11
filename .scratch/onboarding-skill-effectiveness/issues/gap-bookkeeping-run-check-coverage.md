# Capability gap: Require complete worker checks at run grain

Type: task
Status: open
Priority: P1
Blocked by: 47
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [Bookkeeping](../../../skills/bookkeeping/SKILL.md)

## Question

How should the run-grain loader refuse a destination worker's incomplete check response before it releases dependent steps or completes the run?

## Evidence

In [Bookkeeping: Specify generic verification](47-bookkeeping-generic-verification.md#answer), a test-only fault removed the required `silver.landed` result from the real transaction worker's response and kept its other result. On disposable PostgreSQL 16, the same configured target finished and recorded both processed-file receipts. The explicit `silver.landed: false` case stayed open with no receipts. This demonstrates a check-coverage gap at the worker boundary, not that the ordinary Silver worker omits the check.

The run-grain loader's [`_work`](../../../edgar_warehouse/rules/local.py) checks the values it receives without comparing the returned names to the frozen required worker checks. The scope is the generic run-grain contract, not an additional check in any source adapter or an imitation of unit leases and report admission.

## Acceptance checklist

- [ ] Propose and record approval for a focused run-grain acceptance case with an omitted required check and an unchanged fully verified recovery.
- [ ] Require each declared worker check to be present and pass before releasing dependent work; keep missing or failed checks visible and the run incomplete.
- [ ] Verify real stored effects and Journal receipts before and after recovery; keep control-owned manifest checks separate from worker check coverage.
- [ ] Publish the verified change in its own branch and PR.
- [ ] Learning → skill: record the verified completion rule in Bookkeeping's run-grain guidance.
