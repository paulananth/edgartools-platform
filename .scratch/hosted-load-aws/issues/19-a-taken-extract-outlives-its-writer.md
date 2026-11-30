# A run whose taken extract is removed makes its own

Status: open
Type: bug

On the forced load `aws-20261130-force`, `company` failed its first attempt at 14:38 ET: bundles 143 and 144 read the
exchange catalog's extract in bundle 141's folder, `Artifact missing or unreadable`. Bundles 141 and 142 completed in
those seconds, and a complete bundle removes its folder. The next attempt finished both runs at 14:41.

Cause: runs working at once share an extract by its content (`edgar_warehouse/rules/local.py`, `Extracts`): the
exchange catalog every bundle reads. The receipt is checked when it is handed out, and the run that wrote the files
removes them when it is verified. The failure is not a forced load's own: any load with several bundles at once can
meet it, and it costs the step an attempt.

Both rules stay: a verified bundle's files are removed (chain-state ticket 05), and a later run takes an extract
already written (rebuild-priorities ticket 252).

## Checklist
- [x] A failing test: `test_a_run_makes_its_own_extract_when_the_one_it_took_is_removed_before_it_is_read` failed on the old code: the second run's combine raised `Blocked: Artifact missing or unreadable` for the file of the first run's read. (2026-11-30 15:07 ET)
- [x] A run refused for a taken file is worked again with its own extracts; any other refusal is raised once (`test_a_refusal_that_names_no_taken_extract_is_not_worked_again`). (2026-11-30 15:07 ET)
- [ ] Reviewed and merged.
- [ ] Built and deployed.
- [ ] Seen on a load: no step fails for a missing taken file.
- [x] Learning → skill: data-operations `SKILL.md`, the extracts sentence. (2026-11-30 15:07 ET)
