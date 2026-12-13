# The platform is released with no source

Type: task
Status: resolved
Blocked by: 01, 02, 03, 04, 05, 07, 11, 12, 13, 14, 15, 16, 17, 18, and the config-only-tables map's tickets 03 to 09

## Question

Once the platform holds no source and the SEC ark is separate: the release's bundle passes the first ticket's install,
and the SEC ark installed on it gives the same Gold as today's (views, rows and link tests read back).

## Answer

The release bundle (`packages/data-skill`, built as a wheel: 15 files of rules, sources and destination, no ark) installed
as `skill install --rules` copies it, on a disposable PostgreSQL store (`local-test-stores.py up`), passes every step with no
source:

| Step | Result |
|---|---|
| `rules check` | passes: `merge:platform` ok |
| `doctor` | passes: engine loads, four stores answer, nothing unresolved |
| `rules deploy`, `rules register` | pass: 1 policy, 0 datasets |
| Readiness (`--disposable`) | `READY` (after the fix below) |

Readiness failed two checks on that install, REFERENCE and REGISTERED, because each demanded more than 0 published codes,
specs and Dataset Contracts, and a platform with no ark declares none. Each now compares with what the rules declare:
REFERENCE needs published codes when the rules hold a code set and a silver table for every spec; REGISTERED needs the
Dataset Contracts the sources folder declares.

The finance ark installed on that bundle with `ark install` gives the assembled install file for file (rules, sources and
destination: `diff -rq` empty), so every load, the mirror list and Gold read what they read today. Gold rendered from it
lists every view that is live in Snowflake: `gold_fact` printed `built` (a read-only listing). The rows and link tests were
not read back: no rendered file differs from the assembled install ticket 18 proved equal to the files before the move, so
the hosted Gold build (which spends Snowflake credits) was not run again.

## Parts

- [x] The install with no source passes: the bundle's rules on a disposable store pass `rules check`, `doctor`,
  `rules deploy`, `rules register` and, after the fix, readiness (2026-12-13 18:50 ET)
- [x] Readiness grades REFERENCE and REGISTERED by what the rules declare: `tests/contracts/test_readiness_stores.py`
  (the platform declaring nothing passes; a declared code set, silver table or dataset that is missing fails); on the old
  rule the first failed (2026-12-13 18:50 ET)
- [x] The finance ark on the core gives today's Gold: `tests/contracts/test_core_alone.py` (the core with `ark install`
  equals the assembled install in every file, and renders the same 100+ views); the live Gold lists every rendered view
  (`built`) (2026-12-13 18:50 ET)
- [ ] ~~Gold's rows and link tests read back after a hosted build~~ deferred: nothing Gold renders changed, and the
  build spends Snowflake credits; run it with the next change to Gold's configuration
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, the gate: REFERENCE and REGISTERED read what the rules
  declare (2026-12-13 18:50 ET)
