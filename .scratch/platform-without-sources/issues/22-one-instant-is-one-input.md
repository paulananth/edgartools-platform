# One instant is one input

Type: task
Status: resolved
Blocked by: none

## Question

The operator, 2026-12-13: "Fix inconsistent date format". A run's time was held as given: `load --as-of` wrote `Z`,
every capture's stated facts and the journal write `+00:00`, and an operator may give a local offset. The same instant
in two spellings was two inputs: loading one capture again with `observed_at` in `Z` after `-05:00` stopped with
"contradictory publications". Which form does the platform hold, and where is it set?

## Answer

UTC written `+00:00` (as `datetime.isoformat` writes it), the form already stored: all 292 captures' `delivery.json`
facts use it, so nothing held changes. It is set where a run's times come in: the fact parser
(`target_manifest.run_arguments`), the manifest's `as_of` (`write_manifest`) and `load` itself (`--as-of`, its default
and its facts, so the run folder and a forced run's name see one form). A time is written `YYYY-MM-DDThh...`; one without a timezone is refused, and a date or a run label stays as given. A forced
run's name keeps its digits (`+force-YYYYmmddHHMMSS`), so a forced load under way keeps its name.

## Parts

- [x] Measured the stored form: 292 of 292 capture facts are UTC `+00:00` with seconds (2026-12-13 14:05 ET)
- [x] Tests that fail on the old code: one instant in three spellings is three facts; a time without a timezone is
  accepted (`tests/contracts/test_run_times.py`) (2026-12-13 14:05 ET)
- [x] `evidence.utc` and `evidence.held_fact`, used by the fact parser, the manifest and `load`; the load runner writes a
  forced load's time in the same form and reads either (2026-12-13 14:05 ET)
- [x] The company preparation's recorded answers written again: one line, the run's `as_of` spelling (2026-12-13 14:05 ET)
- [x] Proved on a disposable store: `sec.company` (`named-20261210`) loaded with `-05:00` (37 documents), then with `Z`:
  all 37 already loaded (2026-12-13 14:05 ET)
- [x] Learning → skill: `skills/data-onboarding/LOAD.md` says a run's time is held in UTC, any offset accepted (2026-12-13 14:05 ET)
