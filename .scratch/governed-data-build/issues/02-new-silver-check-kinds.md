# The silver check kinds the profile selects and the engine lacks

Type: task
Status: open
Blocked by: none

## What to build

Silver checks have five kinds: `identifier`, `in_set`, `one_value`, `not_after` and `reason_if_empty`. The TestGen method selects a pattern, a lower bound or "not in the future" for a date, and a constant. The silver engine has no kind for them, so they are written in no silver spec.

## Found while writing the N-CEN rules

- A registered silver table refuses a changed spec, and `checks:` counts as a change, so a check cannot be added to a table a store already holds without registering a new table. This is why 85 of the 91 silver specs state no check. A change to `checks:` has to be recorded over the held spec the way a change to words or load mode is, because a check does not change the table's shape.
- A "parts sum to a total" check is needed with an allowance for all zero: on the N-CEN exchange-traded funds, cash plus non-cash percent of creation units is not 100 on 47 purchased and 133 redeemed rows of 1,116, but 39 and 129 of those are all zero (no units that quarter); the real breaches are 8 and 4 rows (one is a negative percent).

## Done when

- A change to `checks:` alone is recorded over a registered spec, and a changed shape is still refused.

- Each missing kind is one generic function with its tests and a declared failure action, shared by every source (no kind named for a source).
- A check that fails a row follows the table's `flag`, `withhold` or `exception` actions.
- The catalog publisher registers a rule of each new kind as a test case.

## Parts

- [x] Let a registered spec take a changed `checks:` (2026-12-14 10:48 ET): the first check on a table made without any adds its `quality` column, and a spec changed only in its checks is recorded over the held one on PostgreSQL and MySQL; `tests/silver_storage/test_delivery.py::test_a_changed_check_is_recorded_over_the_held_spec_and_adds_the_quality_column` failed on the old registry ("holds another spec ... registered as a new table"), and landing the same rows again checks them (the second row flags). Files already processed are skipped by a normal load, because a checks change is not part of the processing identity: they are loaded again with `--force`. The N-CEN patch is applied in ticket 01.
- [ ] Decide, with the operator, which kinds are worth building from the rules written in the register ticket
- [ ] Build each kind once, with a test that fails on the unfixed engine
- [ ] Prove each kind on a real capture on a disposable store
- [ ] Register a rule of each kind in OpenMetadata and read it back
- [ ] Learning → skill: name the skill line this changes, or write "none"
