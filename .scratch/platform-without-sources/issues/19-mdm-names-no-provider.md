# MDM names no provider

Type: task
Status: resolved
Blocked by: 18

## Question

Where do MDM's code, the engine and the core's rules still name SEC, GLEIF, OpenFIGI or their identifiers, and what
replaces each name? Operator, 2026-12-13: "no sec related naming in mdm unless it is part of the finance deployment".

## Answer

A provider's name stays only in the finance ark. In the core, an example in a comment describes the case without the
provider ("an identifier one filer shares with others"), and the engine's tests read invented files: a holdings report
and a registry file, with invented values and check digits. The policy slice's test fixtures are rewritten with the
fingerprint change (ticket 20), which edits the same file.

## Parts

- [x] MDM and mastering code comments name no provider: `merge.py`, `activation.py`, `adapters.py`, `binding.py`,
  `classification.py`, `correction.py`, `quality.py`, `store.py`, `withholding.py`; the engine's `formats.rs`,
  `identifier_types.rs`, `record_values.rs`, `xml.rs`. `git grep -iwE` for the providers, their identifiers and filing
  words finds none in `edgar_warehouse/mdm`, `edgar_warehouse/mastering`, `crates/` or the core's rules, except what
  ticket 20 and ticket 06 own (2026-12-13 11:18 ET)
- [x] The unused `raw_capture.cik` key parser removed (2026-12-13 11:18 ET)
- [x] The engine's tests read invented files and names: `contracts/holdings/` (with a fixture that held a real security
  code and issuer) and `tests/fixtures/registry*`, and the field names and values in the context, object, derivation,
  sequence, pluck, lookup-set, nest, page-terms, parallel-record, SGML, master-record and reading tests (one held a
  real filer number); `cargo test --locked` passes for both crates; `tests/engine/test_source_engine.py` and
  `test_source_worker.py` read the same files (2026-12-13 11:18 ET)
- [x] Unused qualification scripts removed: `crates/source-contract/tests/qualification/`,
  `scripts/qualification/qualify_13f_worker.py`, and the wheel's copy of the 13F test contract, read by nothing
  (2026-12-13 11:12 ET)
- [x] The core's rules name no provider: column definitions in `silver-relationship.yaml` and `silver-set-aside.yaml`
  and the identifier example in `authorised_data_sharing.yaml`; the rules change guard passes. The exposure manifest's
  `config_sha256` reads that file, so the next publish writes a new manifest (2026-12-13 11:18 ET)
- [ ] ~~The policy slice's test fixtures~~ moved to ticket 20: it rewrites `policy_slice.rs`
- [ ] ~~The step names `normalize_text@edgar-conformed-v1` and `normalize_text@sec-legal-form-kept-v1`~~ moved to
  ticket 20: the finance ark's merge rules name them, so renaming them moves those sources' identities
- [ ] ~~The place-tag quality fix reads only US subdivisions in code (`_name_state_marker`)~~ moved to ticket 20: the
  places it accepts become the rule's argument, a rules change of the finance ark
- [ ] ~~`edgar-warehouse` and `edgar_warehouse` in commands and paths~~ deferred to ticket 06: the product's name
- [x] Learning → skill: mdm-engineering's hard stops, "The core names no provider" (2026-12-13 11:12 ET)
