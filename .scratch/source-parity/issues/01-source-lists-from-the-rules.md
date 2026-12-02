# Tests read the source and step lists from the rules

Type: task
Status: open
Blocked by:

## Question

Tests hardcode the source and step lists (`test_source_sequence`, `test_data_skill_bundle_postgres`, `test_load_jobs`, `test_every_source_reaches_mastering`, `test_one_shape`), so every new source edits them and parallel branches conflict. Derive each list from `rules/source-sequence.yaml` and `rules/load-jobs.yaml`, keeping one assertion per behaviour. A code change: ask before coding.

## Checklist

- [ ] Each hardcoded list replaced by the rules file it mirrors; a test fails when a source is added without its registration
- [ ] Learning → skill: INSTALL-SOURCE step 6 shortens, or "none"
