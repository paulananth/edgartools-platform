# One stale subpipeline name in the limits refused every limit and every change

Status: resolved
Type: bug
Owner: claude (operator, 2026-12-18: "fix it all should work seemlessly no contredections between skills, scripts and limits")

## Problem and root cause

The Mac load's `limits.json` held `{"steps": {"13f-filings": 8, "company-facts": 16}, "store_workers": 16}`. `company-facts` was split into `company-facts-part-1` to `-8`, so no
subpipeline has that name. `load_limits.parse` raised on the unknown name, so the load refused the whole version (`limits refused: version 1df1ea3a: no subpipeline named
company-facts; the last ones stand`) and the store's workers stayed at the earlier value; and every `set` was refused with the same message, `--unset-step` included, because
the stale key stayed in the value that `set` validated. Only `set --clear` wrote. Found 2026-12-18 raising the worker limit to 32. A bare `show` also read the AWS parameter
on a Mac whose load follows a file, and said nothing of where it read.

## Checklist

- [x] A limit of a subpipeline the load jobs no longer name is left out and listed under `ignored`, the rest apply, the load's state line says it, and `set` drops it from the file; `test_a_step_the_load_jobs_no_longer_name_is_ignored_and_said_not_a_refusal_of_every_limit` failed before (`ValueError: no subpipeline named gone`) and passes after (2026-12-18 09:23 ET)
- [x] `show` says where it read (the AWS parameter or the file) (2026-12-18 09:23 ET)
- [x] The skill says what a stale name does, and that the board's Worker limit is the smaller of the database's workers and what the compute carries, so 32 on a 6 GB container still reads 14 (2026-12-18 09:23 ET)
- [x] The Mac's limits are `{"steps": {"13f-filings": 8}, "store_workers": 32}` and the running load applied them (`limits applied: version 3cf70c1a`, 09:19:31 ET) (2026-12-18 09:23 ET)
- [x] Learning → skill: `HOSTED-LOADS.md`, the limits notes (2026-12-18 09:23 ET)
