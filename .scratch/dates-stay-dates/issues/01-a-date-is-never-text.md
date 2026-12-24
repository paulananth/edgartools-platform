# A date is never stored as text

Status: resolved

Operator, 2026-12-23: "fix the data onboarding and data profiling to never convert date fields to text", "test
with diffrant formated dates it must work with any date".

Root cause: the drafting script typed a column as a number or as text, never as a date; the profiler knew only ISO
shapes; the reader could read only ISO dates.

## Checklist

- [x] The engine's `date` reads a declared `format`, with or without a time; a two-digit year under `%Y` and a day that does not exist are refused (cargo tests) (2026-12-23 21:06 ET)
- [x] Drafting types a date `DATE` or `TIMESTAMP`, the publication instant included, and stops where the values do not settle the format (`tests/contracts/test_dates_stay_dates.py`; on the old code the month-name date drafted as `VARCHAR`) (2026-12-23 21:06 ET)
- [x] The profiler types date text in any listed spelling as a date (same test file) (2026-12-23 21:06 ET)
- [x] Each spelling drafted, read by the engine and checked, end to end (same test file) (2026-12-23 21:06 ET)
- [x] The profile asks the operator where the values do not settle a date (`01/02/2026`, two-digit year, mixed spellings), in the report's questions (same test file) (2026-12-23 21:06 ET)
- [x] A doubt is resolved from the column's values, then the other dates, and asked only when none settles it (operator: "check other dates and resolves first if not possible then asks"; same test file) (2026-12-23 21:12 ET)
- [x] Review findings fixed: time zone and fraction kept, dates of a second member typed, codes left alone, May not doubted, one list of formats (same test file and cargo tests) (2026-12-23 21:12 ET)
- [x] Skills: reading, data-profiling, data-onboarding (`READING.md`, `SKILL.md`, `TARGETS.md`) (2026-12-23 21:06 ET)
- [x] Second Spec review fixed: file readers type ISO alone, a time zone survives a file, placeholder years and another separator are no evidence, every draft also reads (same test file and cargo tests) (2026-12-23 21:17 ET)
- [x] Review: Standards, Spec (twice) and GoF, all `risky-reviewer` (2026-12-23 21:17 ET)
- [x] Merge: PR #3003, CI green; Tessl did not review (out of credits) (2026-12-23 21:31 ET)
- [ ] ~~`ticket 02`: the date columns already landed as text~~ deferred to ticket 02: it is that ticket
- [x] Learning → skill: the date rules in data-platform READING.md (Calendar dates), data-profiling SKILL.md and data-onboarding TARGETS.md (2026-12-23 21:31 ET)
