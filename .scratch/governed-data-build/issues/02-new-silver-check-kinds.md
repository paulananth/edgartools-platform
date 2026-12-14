# The silver check kinds the profile selects and the engine lacks

Type: task
Status: open
Blocked by: none

## What to build

Silver checks have five kinds: `identifier`, `in_set`, `one_value`, `not_after` and `reason_if_empty`. The TestGen method selects a pattern, a lower bound or "not in the future" for a date, and a constant. The silver engine has no kind for them, so they are written in no silver spec.

## Done when

- Each missing kind is one generic function with its tests and a declared failure action, shared by every source (no kind named for a source).
- A check that fails a row follows the table's `flag`, `withhold` or `exception` actions.
- The catalog publisher registers a rule of each new kind as a test case.

## Parts

- [ ] Decide, with the operator, which kinds are worth building from the rules written in the register ticket
- [ ] Build each kind once, with a test that fails on the unfixed engine
- [ ] Prove each kind on a real capture on a disposable store
- [ ] Register a rule of each kind in OpenMetadata and read it back
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
