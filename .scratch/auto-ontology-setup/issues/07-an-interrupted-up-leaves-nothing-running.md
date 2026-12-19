# 07. An interrupted `up` leaves no gateway running

Status: resolved

The Tessl Reviewer's finding on #2850, read by the merge watcher (2026-12-19): an `up` that ends before it records the
process it started (an interrupt, an exit while waiting) left that process running with no record, which `stop` and
`check` then treat as another service.

- [x] However `up` ends before the record is written, the process it started is stopped. Proved live, not by a unit test (process launch and a signal): interrupted 1 s after litellm started, main's `up` left 1 listener and 1 litellm process with no record; the fixed `up` left 0 and 0. Restored, `check --container` PASS in both containers (2026-12-19 11:59 ET)
- [x] Review: Standards, Spec and GoF: a ten-line wrap of one function's wait in a `try`; the Tessl finding is its review (2026-12-19 11:59 ET)
- [x] Learning → skill: none (2026-12-19 11:59 ET)
