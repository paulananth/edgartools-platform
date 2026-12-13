# The mastering engine's settings name no source's field or table

Type: task
Status: resolved
Blocked by: none

## Question

`rules/mastering/engine-v1.yaml` is the platform's mastering engine, yet it names one source's jurisdiction table
(`edgar-iso-v1`, its `default_jurisdiction_table`) and one source's status field (`gleif_entity_status`). Which of
these are the engine's own settings with a neutral name, and which move to the finance ark's rules?

## Answer

None of them is the engine's own: the jurisdiction table, the default comparison, every field a pair comparison names,
the kinds, the profiles and the waterfall's vocabulary all describe the finance ark's sources and kinds. The engine's
settings are a shared list: the core's `engine-v1.yaml` gives only the version, and `engine-v1.finance.yaml` gives
every other section. A section no ark gives is empty (no kinds, no comparisons, no waterfall), and a default with no
table or comparison it names is refused. Both files are pinned with the code a run executes, and a change to either
in a running process is refused. The engine settings are not in a source's processing identity, so nothing
reprocesses.

## Parts

- [x] Each source-named setting moved to the finance ark's part; the core's file names no source, kind or field: the
  combined settings equal the single file's on main (10 sections, compared once), `test_a_core_with_no_ark_names_no_kind_or_comparison`,
  `test_an_ark_part_gives_its_sections` (2026-12-12 21:00 ET)
- [x] A core install with no ark imports mastering, finds no waterfall and checks a policy:
  `test_mastering_runs_its_checks_with_no_ark` (2026-12-12 21:00 ET)
- [x] Both files pinned and guarded against change in a running process: `test_configuration_is_part_of_the_execution_identity`,
  the drift test's `ark part` case; `tests/mdm` 1,057 and `tests/unit` 3,456 passed (2026-12-12 21:00 ET)
- [x] Learning → skill: data-modeling and mdm-engineering REFINING-RULES name `engine-v1.<ark>.yaml` as where the
  waterfall vocabulary and pair comparisons are declared; security-master LISTINGS names the finance part (2026-12-12 21:00 ET)
