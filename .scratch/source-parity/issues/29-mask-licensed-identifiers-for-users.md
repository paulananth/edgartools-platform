# A CUSIP is processed and stored, and masked wherever a user sees it

Type: task
Status: open
Blocked by:

## Question

The operator's ruling: a CUSIP may be processed and stored; it is never shown to a user. Treat it like a personal value: mask it, do not refuse it. Find every place a user can see one (profile samples, catalog descriptions and samples, `silver describe`, agent answers, Gold views, the exported files) and mask it there; mark the CUSIP columns of the silver specs `personal`. Marking a column changes comments only, so the registry accepts it. Masking in a view or an export may need code: ask before coding.

## Checklist

- [ ] Inventory: each user-visible place a CUSIP can appear, by count
- [ ] CUSIP columns marked `personal` in the silver specs; Mapping Documents regenerated
- [ ] Masking applied where users read (config first; a code gap becomes its own ticket)
- [ ] Learning → skill: data-profiling sensitivity row, done with this ticket
