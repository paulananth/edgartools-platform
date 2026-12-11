# The SGML container's envelope is declared

Type: task
Status: open
Blocked by: none

## Question

The engine's SGML reader (`crates/source-contract/src/formats.rs`, `sgml_document`) requires a file to start with
`<SEC-DOCUMENT>` and to hold a `<SEC-HEADER>`, so only one provider's submissions can be read as SGML. Declare the
envelope and header tags in the reading's `container` settings, so the reader names no provider, and prove the SEC
submissions read unchanged (the engine's SGML tests and a retained submission) and a file without the declared
envelope refused.

## Parts

- [ ] The envelope and header tags read from the container's settings; `formats.rs` names no provider; SGML tests and a retained submission unchanged
- [ ] Learning → skill: data-onboarding (an SGML container declares its envelope)
