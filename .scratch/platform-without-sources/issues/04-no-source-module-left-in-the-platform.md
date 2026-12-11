# No module of one source is left in the platform

Type: task
Status: resolved
Blocked by: none

## Question

`edgar_warehouse/mdm/sec_company.py` reads one source's contract by name, and nothing imports it (2026-12-10). Remove it,
and find any other module, command or default that names one source (`silver line-items` and `silver measures` go with
the config-only tickets that delete their code).

## Parts

- [x] Each module, command and default naming one source listed (a search of `edgar_warehouse/` and `crates/*/src` for source, provider and identifier names outside comments and invented test values); the unused ones removed, the rest ticketed (2026-12-11 17:54 ET):
  - `mdm/sec_company.py`, `mdm/gleif_publication.py`: no production caller; removed with config-only-tables ticket 15, the tests reading the contracts through `rules.files`
  - the Merge Stage's `lei` column (`mastering/merge.py`, `store.py`, both schemas): config-only-tables ticket 16
  - the SEC hosts and the `sec.conditional` capability (`workers/provider_transport.py`, `provider_capture.py`, `rules/acquisition_authority.py`): ticket 02
  - the fundamentals tables and the source display words (`rules/catalog.py`): ticket 03
  - the engine's Python module `edgar_control` (`crates/control-contract/src/lib.rs`): ticket 06
  - the SGML reader's `<SEC-DOCUMENT>` and `<SEC-HEADER>` envelope (`crates/source-contract/src/formats.rs`): ticket 09
  - no command names a source: `silver line-items` and `silver measures` are gone with the config-only tickets
- [x] Learning → skill: none; "Always build generic" and the configuration-only rule already say it (2026-12-11 17:54 ET)
