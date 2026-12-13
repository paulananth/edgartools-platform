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
  `correction.py`, `quality.py`, `withholding.py`; the engine's `formats.rs`, `identifier_types.rs`, `record_values.rs`,
  `xml.rs`. `git grep` finds no provider or provider identifier in `edgar_warehouse/mdm`, `edgar_warehouse/mastering`
  or `crates/` outside the policy slice (2026-12-13 11:12 ET)
- [x] The engine's tests read invented files: `contracts/holdings/` (with a fixture that held a real security code and
  issuer) and `tests/fixtures/registry*`; `cargo test --locked` for `source-contract` passes (2026-12-13 11:12 ET)
- [x] Unused qualification scripts removed: `crates/source-contract/tests/qualification/` and
  `scripts/qualification/qualify_13f_worker.py`, read by nothing (2026-12-13 11:12 ET)
- [x] The core's rules name no provider: a column definition in `silver-relationship.yaml` and the identifier example in
  `authorised_data_sharing.yaml`; the rules change guard passes (2026-12-13 11:12 ET)
- [ ] ~~The policy slice's test fixtures~~ moved to ticket 20: it rewrites `policy_slice.rs`
- [x] Learning → skill: mdm-engineering's hard stops, "The core names no provider" (2026-12-13 11:12 ET)
