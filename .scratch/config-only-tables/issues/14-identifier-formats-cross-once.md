# An identifier type crosses into the engine once; each value crosses alone

Type: task
Status: resolved
Blocked by: 06

## Question

The declared identifier formats run 4 to 27 times slower per value than the hand-written Python they replaced: every
value crossed into the engine as a JSON command carrying its whole declaration, which the engine wrote out again as
text to find its cached check (operator, 2026-12-11: "fix the identifier format overhead first").

## Parts

- [x] Failing test first: `test_a_declaration_is_checked_once_into_a_handle_that_formats_each_value` failed on origin/main with `AttributeError: module 'source_contract' has no attribute 'IdentifierType'`; passes here (2026-12-11 17:05 ET)
- [x] The engine's `IdentifierType` holds one checked declaration (`summary`, `format(value)`); a value crosses as itself (text, none, a truth value, a number, a mapping or a list; any other object by its text) and the answer comes back as `(value, refusal)`. Python's `IdentifierType` keeps the handle; the JSON command and its per-call declaration are gone. Crate 37 test binaries under `--locked`; MDM and unit 605 passed (2026-12-11 17:05 ET)
- [x] Measured on this Mac, per value, on retained real values (76,230 SEC submissions, 200,000 ISIN-to-LEI rows); before ticket 06 / with the JSON command / with the handle, the same answers in all three (0 differ):
  - `sec_cik`: 0.3 / 8.1 / 0.5 µs
  - `lei`: 2.0 / 8.9 / 0.9 µs
  - `name_id`: 1.9 / 9.8 / 3.4 µs
  - `name_place_id`: 3.4 / 13.8 / 4.3 µs
  - `issuer_symbol_id`: 1.9 / 10.9 / 2.7 µs
  (2026-12-11 17:05 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: every realistic value gives the old path's answer (key order kept, floats exact); a list that holds itself is refused at 64 levels instead of overflowing the stack; each kind of Python value has a written answer in `test_the_handle_reads_each_kind_of_python_value_as_json_does` (a truth value, a float, an integer beyond 64 bits, a tuple, a text subclass, NaN, a false field); GoF "leave it", with a comment on why the converter is not `from_py`; 49 identifier tests (2026-12-11 17:05 ET)
- [x] The handle is made through the one engine facade (`source_engine.identifier_type`): CI failed `tests/architecture/test_engine_boundary.py::test_only_the_facade_imports_the_engine` with `{'mdm/identifier_types.py', 'rules/source_engine.py'} != {'rules/source_engine.py'}`; it passes with the 49 identifier tests (2026-12-11 17:16 ET)
- [x] Learning → skill: none; the rule it follows ("Choose the cheapest proof" and the performance-tuning skill's "do it once") is already written (2026-12-11 17:05 ET)
