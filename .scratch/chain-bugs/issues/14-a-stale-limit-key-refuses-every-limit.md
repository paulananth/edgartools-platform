# One stale subpipeline name in the limits refuses every limit and every change

Status: open
Type: bug
Owner: unassigned

## Problem and root cause

The Mac load's `limits.json` held `{"steps": {"13f-filings": 8, "company-facts": 16}, "store_workers": 16}`. `company-facts` was split into `company-facts-part-1` to `-8`,
so no subpipeline has that name. The load refused the whole version (`limits refused: version 1df1ea3a: no subpipeline named company-facts; the last ones stand`),
so the store's workers stayed at the earlier value, and `load_limits.py set --store-workers 32 --unset-step company-facts` was refused with the same message: the
command validates the file as it would be after the change, and the stale key stays in it, so nothing but `set --clear` writes. Found 2026-12-18 when the worker limit was raised
to 32.

## Checklist

- [x] The skill says what the refusal does, where the file is on this Mac and how to rewrite it (`HOSTED-LOADS.md`, the limits table notes) (2026-12-18 09:19 ET)
- [x] The limits on this Mac are rewritten to `{"steps": {"13f-filings": 8}, "store_workers": 32}` with `set --clear` (2026-12-18 09:19 ET)
- [ ] `--unset-step <name>` removes a step the load jobs no longer name, and a load drops such a step (saying so) instead of refusing every other limit, with a test that failed first (a limits file naming a gone subpipeline is applied minus that step)
- [ ] Learning → skill: `HOSTED-LOADS.md`, the limits notes, when the code part lands (the added sentence goes)
