# A merged batch is recorded in UTC

Type: task
Status: resolved
Blocked by: none

## Question

Installing Bezalel from `main` and loading `sec.company` (`named-20261210`, 37 documents) into a disposable store with
`--as-of 2026-12-13T12:00:00-05:00` stopped at the merge: "Journal timestamp must have UTC timezone". The Merge Stage
records each merged batch in the Change Journal at the run's `as_of` as given, while the journal holds UTC only; the
file events beside it already convert (`changed_files.record_input`). The stopped run is finished first by every later
load of the target, so one run given a local offset blocked the target for good.

## Parts

- [x] A test that fails on the old code with the journal's refusal, "Journal timestamp must have UTC timezone"
  (`tests/contracts/test_merge_batch_record.py`) (2026-12-13 13:50 ET)
- [x] The batch's record takes the run's time in UTC (`mastering_merge._record`, `evidence.instant`) (2026-12-13 13:50 ET)
- [x] Proved on the disposable store: the stopped run finished, MDM holds 36 Company masters from the 37 documents, and a
  second load found all 37 already loaded (2026-12-13 13:50 ET)
- [x] Learning → skill: none; the journal's UTC rule is in its contract, and this was a caller not following it (2026-12-13 13:50 ET)
