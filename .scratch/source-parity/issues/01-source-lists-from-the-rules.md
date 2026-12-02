# Tests read the source and step lists from the rules

Type: task
Status: claimed
Blocked by:

## Question

Tests hardcode the source and step lists (`test_source_sequence`, `test_data_skill_bundle_postgres`, `test_load_jobs`, `test_every_source_reaches_mastering`, `test_one_shape`), so every new source edits them and parallel branches conflict. Derive each list from `rules/source-sequence.yaml` and `rules/load-jobs.yaml`, keeping one assertion per behaviour. A code change: ask before coding.

## Checklist

- [x] Operator authorized the proposed generic load-job registration-test fix with "continue"; this bounded slice changes test infrastructure only, with no application code or source-specific branch (2026-12-02 17:59 ET)
- [x] Load-job input-routing check derives its cases from configured steps and independently checks declared source inputs; valid added job passes, misrouted folder fails; 327 load-job tests pass (2026-12-02 17:59 ET)
- [ ] Each hardcoded list replaced by the rules file it mirrors; a test fails when a source is added without its registration
- [ ] Learning → skill: INSTALL-SOURCE step 6 shortens, or "none"
