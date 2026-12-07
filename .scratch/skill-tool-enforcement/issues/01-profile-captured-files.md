# Require execution evidence for captured-file profiling

Status: resolved
Type: task

The pilot is an explicit local profiling task, not an always-on hook or a model setting. The caller supplies the approved capture paths and hashes, private output, and profiling settings. Advice, database profiling, comparison and approval use their own routes.

## Parts

- [x] The explicit `profile_dataset` command binds the captured bytes to the task and emits a receipt only after checking all four artifacts; CLI tests measured local CSV and archive rows and refused incomplete writes. (2026-12-06 20:23 ET)
- [x] The reuse gate verifies the caller-retained receipt without re-profiling, and refuses changed inputs, settings, output bytes, and approval changes; profiling gate tests verified both paths. (2026-12-06 20:23 ET)
- [x] The skill routes explicit captured-file work through the receipt gate; profiling, genericity and installed skill bundle checks passed (255 tests). (2026-12-06 20:23 ET)
- [x] Keep the skill under the CI line limit with task schema and example in CLI help: 496 lines, `profile_dataset.py --help` rendered the task format, and 261 skill budget, profiler and bundle checks passed. (2026-12-06 20:43 ET)
- [x] Learning → skill: `data-profiling/SKILL.md`, “Run this phase,” states which invocation supplies trusted evidence and how to handle a refusal. (2026-12-06 20:23 ET)
