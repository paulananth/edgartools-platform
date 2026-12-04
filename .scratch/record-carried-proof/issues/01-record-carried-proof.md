# Record carried-forward MDM proof

Type: task
Status: open

## Question

How should a Rules version record that existing proof covers its changed rules without claiming a new run?

## Failing behavior example

Given a Rules version whose only mapping change has already been proved in a merged PR at the required proof level, an operator cannot register that evidence against the version with `edgar-warehouse rules record-proof`: the Rules CLI has no such subcommand. The operator must run the applicable proof instead. This is a missing capability, not a failure of the proof runner.

A supported operation must read back the version and its evidence reference without starting a run. It must refuse evidence that does not cover the changed rules.

## Checklist

- [ ] Decide how a proof reference binds to the version and its changed rules.
- [ ] Verify that covered evidence is recorded without a run and uncovered changes are refused.
- [ ] Learning → skill.
