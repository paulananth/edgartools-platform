# The SGML container's envelope is declared

Type: task
Status: resolved
Blocked by: none

## Question

The engine's SGML reader (`crates/source-contract/src/formats.rs`, `sgml_document`) requires a file to start with
`<SEC-DOCUMENT>` and to hold a `<SEC-HEADER>`, so only one provider's submissions can be read as SGML. Declare the
envelope and header tags in the reading's `container` settings, so the reader names no provider, and prove the SEC
submissions read unchanged (the engine's SGML tests and a retained submission) and a file without the declared
envelope refused.

## Parts

- [x] The envelope and header tags read from the container's settings; `formats.rs` names no provider; SGML tests and a retained submission unchanged (2026-12-11 19:19 ET):
  - `container: sgml` requires `read.envelope: {start, header}` (capitals, digits, hyphens), a key beside `container` since `container` is one word; `formats::sgml_document` takes them; a reading without one, or with an envelope and no SGML container, is refused at load
  - the three SEC readings (`sec.ownership/ownership-sgml.yaml`, `ownership-security-sgml.yaml`, `sec.filing/insider-filing-sgml.yaml`) declare `{start: SEC-DOCUMENT, header: SEC-HEADER}`; the engine's tests use invented tags
  - failing first: `crates/source-contract/tests/sgml.rs::the_envelope_is_the_readings_own_and_a_file_without_it_is_refused` panicked at its first assertion (a reading without an envelope loaded), and the 7 tests reading `<SAMPLE-DOCUMENT>` files were refused `malformed` ("an SGML submission starts with <SEC-DOCUMENT>"); with the change the crate's 9 SGML tests (rewritten for invented tags, a wrong header tag refused too), 41 Python SGML and ownership reading tests and 3 ownership integration tests pass
  - 2,000 retained `sec.ownership` submissions read by the three readings on `main` and on this branch: 0 of 4,125 readings differ
  - the readings' files change, so `sec.ownership` and `sec.filing` process their files once more on their next load
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: error texts and codes for the SEC tags are as before; a wrong header tag is tested; the engine states the envelope `validate` requires instead of a silent default; `docs/specs/source-contract/spec.md` names `container: sgml` with its envelope; GoF "leave it" (2026-12-11 19:19 ET)
- [x] Learning → skill: data-platform READING, "The XML document inside an SGML submission file": the reading names its envelope; the engine knows no publisher's tags (the reading guide is where `container` lives, not data-onboarding) (2026-12-11 19:19 ET)
