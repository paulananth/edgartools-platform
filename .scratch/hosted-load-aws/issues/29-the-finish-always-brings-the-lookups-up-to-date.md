# 29: The finish always brings the lookups up to date

Status: resolved
Type: task
Owner: claude (operator, 2026-12-07: "why do we have a on off lookup build", then "yes" to opening this ticket)

## Problem and root cause

`load_jobs.finish` builds the name, detail and cross-reference lookups only when asked (`--finish --lookups`), because a load reads
none of them and building re-derives every master. The result: `mastering_lookup` held 0 rows on the hosted store, a reader refuses
until the lookups are built, and the AWS machine's finish input has no `lookups` field, so the hosted loads cannot ask for them. The
first build had to be run by hand from the Mac (11.7 million mastering records; about 24,000 masters a minute measured over the first
two minutes, an upper bound of about 8 hours, an estimate).

Root cause: a cost saved on every load by leaving a duty undone, then an on/off flag nothing on the hosted path can switch on. The
build is incremental (it reads the masters that changed since the last file and commits each page), so only the first build is large.

## Checklist

- [ ] ~~The first full build finishes on the hosted store (running from the Mac since 2026-12-07; resumable); read back the row count.~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [ ] ~~Measure the delta cost (this reverses `mastering-lookups/01`'s over-processing call, so the figure decides whether it stays): the lookups build after the next real load, with its time and the masters it processed (counts only).~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [x] The finish builds the lookups every time (2026-12-07 20:55 ET: `tests/unit/test_load_jobs.py`, 455 pass; before the change `test_the_finish_brings_the_lookups_up_to_date_before_the_links` failed because the finish ran only `silver links`, and the failing-build and chain tests failed the same way); the `--lookups` flag, its parameter in `finish()` and its refusal are removed, with the
  skills and runbook lines that name it (`load_jobs.py`, `docs/runbooks/edgar-intelligence/init.md`, `daily-run.md`, `HOSTED-LOADS.md`).
  Test: a finish with no flag builds the lookups; the test fails before the change because the finish does not build them.
- [ ] ~~Ticket `gold-readiness/16` part "Build the venue lookup" reads back through the built lookup.~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
- [ ] ~~Learning → skill: `skills/data-operations` (the finish builds the lookups, and what the first build costs), or none.~~ deferred to `platform-without-sources/29`: the lookup table is removed (operator, 2026-12-22: "Remove all of it (Recommended)")
