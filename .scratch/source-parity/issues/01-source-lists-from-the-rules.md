# Tests read the source and step lists from the rules

Type: task
Status: resolved
Blocked by:

## Question

Tests hardcode the source and step lists (`test_source_sequence`, `test_data_skill_bundle_postgres`, `test_load_jobs`, `test_every_source_reaches_mastering`, `test_one_shape`), so every new source edits them and parallel branches conflict. Derive each list from `rules/source-sequence.yaml` and `rules/load-jobs.yaml`, keeping one assertion per behaviour. A code change: ask before coding.

## Checklist

- [x] Operator authorized the proposed generic load-job registration-test fix with "continue"; this bounded slice changes test infrastructure only, with no application code or source-specific branch (2026-12-02 17:59 ET)
- [x] Load-job input-routing check derives its cases from configured steps and independently checks declared source inputs; valid added job passes, misrouted folder fails; 327 load-job tests pass (2026-12-02 17:59 ET)
- [x] The source order, per-source list, silver-only list, lane set and the recorded step file (`load_target_steps.json`, deleted) replaced by what `rules/source-sequence.yaml`, `rules/load-jobs.yaml` and the sources' own files say (`tests/support/source_order.py`); with one source's sequence entry removed, 2 tests fail (2026-12-03 06:44 ET)
- [x] Learning → skill: data-onboarding SKILL.md "What a new source moves" names the two rules files instead of five test lists (2026-12-03 06:44 ET)
- [x] The operator's word to code: "go implement 1" (2026-12-03 06:44 ET)
