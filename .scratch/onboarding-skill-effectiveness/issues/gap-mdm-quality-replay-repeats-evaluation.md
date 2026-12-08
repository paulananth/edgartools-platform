# Decide when a lost-report replay can reuse MDM quality evidence

Type: task
Status: open
Blocked by: 30
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)

## Question

When the mastering worker committed a batch and wrote its immutable receipt but Bookkeeping did not receive the report, can recovery reuse verified quality evidence without running the source check again?

## Evidence and bounds

[Data Quality: Measure effectiveness](30-data-quality-effectiveness.md#answer) observed two check evaluations on initial execution and two on replay, in each pinned revision. The replay produced the same receipt and did not duplicate staged rows or evidence. Mastering owns the evidence it emits and Bookkeeping owns admission. Count the repeated evaluations separately from duplicated writes or results. Do not skip verification, expand runtime permissions, or change handling of a missing, stale, or mismatched receipt.

## Parts

- [ ] Decide with MDM Engineering and Bookkeeping which input, rule, receipt and store evidence can justify reuse at this recovery boundary.
- [ ] Specify measures of avoided check work and acceptance cases for matching, missing and mismatched evidence before proposing a change.
- [ ] Learning → skill: record the governing replay and evidence rule, or none.
