# Quality result history

For per-load publication, [`rules catalog publish --bookkeeping-run`](../SKILL.md#quality-publication)
reads verified Bookkeeping receipts and also reconciles the configured
metadata. Use the supported publisher with both scopes authorized, not a
separate hand-written API procedure.

For each case and load, this publisher sends a result to
`POST /api/v1/dataQuality/testCases/testCaseResults/{caseFQN}` with `timestamp`,
`testCaseStatus` (`Success`, `Failed` or `Aborted`), `result`, `passedRows`, `failedRows`,
and `testResultValue`.
The publisher reads the exact timestamp back with
`GET /api/v1/dataQuality/testCases/testCaseResults/{caseFQN}?startTs={timestamp}&endTs={timestamp}`
using the FQN as one URL-encoded path segment. Require exactly one row with
that timestamp; compare all six fields. `testResultValue` has `rowsChecked` and
`rowsFailed` name/value entries with string values; `passedRows` is
`rowsChecked - rowsFailed`. A successful HTTP response alone does not confirm
publication.

OpenMetadata history timestamps have millisecond precision. When multiple
work units for one case share the same observed millisecond, assign deterministic
adjacent millisecond history keys so each load remains distinct. Preserve each
receipt's original observation time in the result detail; the API timestamp is
the unique history key, not a replacement for that observation time. Read back
each exact assigned key before reporting confirmation.

For MDM aggregate results, use the immutable Bookkeeping run creation time as
the per-run history key. Keep receipt observation times in the load correlation.
This lets an incomplete `Aborted` result and a later completed result update
the same timestamp through the bounded correction/readback path instead of
creating a second result for one run.

Treat an identical result at the same timestamp as an idempotent replay.
Duplicate or mismatching history is an error to resolve, not a reason to POST
again blindly. On OpenMetadata 2.0.2, a timestamp-specific `PATCH` can correct
one mismatching result; make at most one correction attempt, then require exact
readback.

## Capturing results before a reset

A catalog reset deletes the owned quality cases, and their results go with
them. The publisher restores results from a `--results` file or a
`--bookkeeping-run`; it cannot rebuild them from the server it just emptied.
Capture them first: for each owned case,
`GET /api/v1/dataQuality/testCases/testCaseResults/{caseFQN}` returns every
result row it holds. The response rows carry the server's own fields
(`timestamp`, `testCaseStatus`, `result`, `passedRows`, `failedRows`,
`testResultValue`); the `--results` file wants a different shape, so convert
on the way out. Each entry under a case name carries `rows_checked`,
`rows_failed`, `on_fail` (`flag`, `withhold` or `exception`) and `at` (an ISO 8601
instant), plus the optional `correlation`. `passedRows + failedRows` is
`rows_checked`. The `result` text carries the load reference after `Load: `,
which is the `correlation`; keep it, because it identifies the load. The
publisher rebuilds the server's `result` text from these fields, so it does
not need the captured text itself.
Remap a case whose source version moved to the plan's current name, then
republish and require the readback to confirm every result.

This API behavior does not establish that the platform supplied complete,
verified evidence for the load. Publish only counts from Bookkeeping-admitted
work units. For incomplete evidence, use `Aborted`, include explicit
incomplete/unknown detail, and report only verified counts; never translate
unknown into pass or fail. Require the same exact timestamped readback before
confirming an `Aborted` result. If a check has no verified work-unit evidence,
do not invent a zero-count result.

## Removing results a test load posted

A load posts its silver counts whenever the catalog settings are in its environment, so a test load that sourced them leaves results
on the real catalog's cases. The load's `quality results sent to the catalog: N` line counts the API writes it made, not the results
stored: a correction of a result adds a write, and an identical replay adds none. Remove only what this load stored:

1. Plan the rules (`catalog.plan`) and, for each planned case, read its results inside the run's time window only
   (`GET /dataQuality/testCases/testCaseResults/{case fqn}?startTs=<from>&endTs=<to>`, the case fqn percent-encoded in full).
   Take the window from the load's own start and finish, with a few minutes of margin. Results outside it were not this load's:
   leave older ones as they are.
2. Every result found must sit on a case the load's tables own, and the count must not exceed N (a correction makes N larger than
   the stored count; a count below N is reported, never forced to match). Stop when a result sits on another case or the count exceeds N.
3. Delete each by its case and timestamp (`DELETE /dataQuality/testCases/testCaseResults/{case fqn}/{timestamp}`).
4. Read the window again: it must hold 0 results. Report the count removed and what was left alone.

## What the shipped UI shows

Verified in the browser against OpenMetadata 2.0.7.

- The Test Case Results tab shows the **newest** result's full text, so the
  Bookkeeping run, step, work unit, attempt and observation time are readable
  there. The publisher puts that load reference in the result detail, which is
  what makes the newest load identifiable.
- History is a **chart**, not a list: one point per result over a 30-day axis,
  with `rowsChecked` and `rowsFailed` series. There is no per-point tooltip and
  no result table, so an **older** load's result text is not readable in the
  UI. Read it through
  `GET /api/v1/dataQuality/testCases/testCaseResults/{caseFQN}`.
- The states an operator can see are confirmed (`Last Run Success`), failed
  (`Last Run Failed`, with the failed-row count and an incident), and never run
  (`Last Run Not run yet`, an empty chart, and "We couldn't find any test
  results from Last 30 days.").
- The result status vocabulary is `Success`, `Failed` and `Aborted` only; the
  server refuses `Pending` and `Unknown` with HTTP 400. Publish incomplete
  evidence as `Aborted`, with verified counts and explicit unknown detail.
- The Test Cases list, the Test Suites list and a table's Data Quality panel
  show the last run or a summary only. None of them shows per-load history.

## MDM quality evidence

MDM checks remain in each source's registered quality contract. Every source
adapter uses the shared evaluator and emits the same versioned evidence shape;
do not add source-specific result adapters or entity branches. Counts use the
configured check id and kind, distinguishing `flag`, `withhold`, and
`exception`. An exception ends evaluation for that record at the failed check;
later checks are unknown for that record. Missing or incomplete evidence is
never a pass or fail.

Every load records MDM evidence ([Bookkeeping recovery](../../bookkeeping/RECOVERY.md)). Bookkeeping admits immutable unit receipts. OpenMetadata is the
single user-facing results surface; it receives only counts from verified
work. Incomplete evidence is `Aborted` with explicit incomplete/unknown detail
and requires exact timestamped readback.
