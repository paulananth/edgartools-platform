# The Rust tests assert behaviour

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "Yes" (audit the 303 Rust tests under `crates/`, the part ticket 26 deferred). Does any of them
check no behaviour?

## Answer

None is removed. Measured by a scan of all 303 `#[test]` functions in `crates/source-contract` and
`crates/control-contract`: every test makes at least one assertion or checks a refusal; none asserts `true`, a default
or an empty length only; no two tests have the same body; the 14 tests of three lines or fewer each call the engine and
assert its answer or its refusal (a refusal's code or message is read, not only that one happened); none is named for a
getter, a default, `Debug`, `Clone` or a serialization round trip.

## Parts

- [x] Scan of 303 Rust tests: assertions, trivial asserts, duplicate bodies, getter-like names, the 14 shortest read (2026-12-13 17:05 ET)
- [x] Nothing removed, so no `crates/` diff and no test run (2026-12-13 17:05 ET)
- [x] Learning → skill: none
