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

- A change to `checks:` alone is recorded over a registered spec, a changed shape is still refused, and no DQ check adds a column.

- Each missing kind is one generic function with its tests and a declared failure action, shared by every source (no kind named for a source).
- A check that fails a row follows the table's `flag`, `withhold` or `exception` actions.
- The catalog publisher registers a rule of each new kind as a test case.

## Parts

- [x] Let a registered spec take a changed `checks:`, and add no column (2026-12-14 11:12 ET): operator, 2026-12-14: "Yes, KISS and 7 wastes" and "do not add any additional columns; dq is maintained in open metadata". DQ checks build no table, so `checks` is out of the table's shape: a spec changed only in its checks is recorded over the held one, the `quality` column and its write path are removed (a flagged row lands and the landing report counts it), and a changed column is still refused. `tests/silver_storage/test_delivery.py::test_a_changed_dq_check_is_recorded_over_the_held_spec_and_adds_no_column` and `::test_quality_and_configured_master_links` failed on the old engine (the registry refusal; the column present); PostgreSQL and MySQL pass (95 each), and `tests/integration/test_silver_writer_postgres.py` (21). A checks change is not in a file's processing identity, so files already processed are loaded again with `--force`. A table that already holds a `quality` column keeps it unused (tested on both engines); the values in rows landed earlier stay as they were and are not current. A MySQL store registers its specs again, because the staging table is named from the shape. The N-CEN patch is applied in ticket 01.
- [x] One format: DQ checks are listed under `dq_checks` in a silver spec and in a `quality.yaml` block (2026-12-14 11:29 ET): operator, 2026-12-14: "Need one consistent format", "Rename". 16 silver specs and 10 `quality.yaml` files renamed; the engine, the catalog plan, the Mapping Document writer, `quality_plan.py`, the tests, the skills and the docs read the new key, and the old key is refused (`tests/contracts/test_dq_checks_key.py` failed on the old code). Not renamed: the key of the landing report and of the Bookkeeping receipt (evidence), the Bookkeeping step `checks`, and the `checks` of a source reading and of a combine. Each store registers its silver specs again before its next load, and the next load of the ten sources with a `quality.yaml` reads their files again, since their Dataset Contract documents changed (measured on `sec.company`: its Dataset Contract document digest is `d5e75a750e98` with the old key and `c660741e01c1` with the new one, and the processing identity is derived from those documents in `mdm/changed_files.py`; a real reload was not run). `quality_plan.py draft` and `measure` were run on invented findings and write and read `dq_checks`.
- [ ] Decide, with the operator, which kinds are worth building from the rules written in the register ticket
- [ ] Build each kind once, with a test that fails on the unfixed engine
- [ ] Prove each kind on a real capture on a disposable store
- [ ] Register a rule of each kind in OpenMetadata and read it back
- [ ] Learning → skill: name the skill line this changes, or write "none"
