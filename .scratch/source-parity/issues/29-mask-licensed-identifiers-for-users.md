# A CUSIP is processed and stored, and masked wherever a user sees it

Type: task
Status: resolved
Blocked by:

## Question

The operator's ruling: a CUSIP may be processed and stored; it is never shown to a user. Treat it like a personal value: mask it, do not refuse it. Find every place a user can see one (profile samples, catalog descriptions and samples, `silver describe`, agent answers, Gold views, the exported files) and mask it there; mark the CUSIP columns of the silver specs `personal`. Marking a column changes comments only, so the registry accepts it. Masking in a view or an export may need code: ask before coding.

## Checklist

- [x] Inventory, by count (2026-12-03 06:40 ET): 2 silver columns hold one (13F `cusip`; N-PORT `security_key`, which is the CUSIP else the ISIN); 3 Gold objects carry one (the security dimension's `cusip`, the 13F holding fact's `cusip`, the N-PORT holding fact's `security_key`); 1 MDM identifier namespace (`cusip` in the identifier table) and the master's body; 0 catalog descriptions, profile summaries or `silver describe` outputs hold a value (they hold definitions only); no code in the repository writes an agent answer or an export file, so those 2 places are the mirror's (ticket 36). A US or Canadian ISIN embeds its CUSIP: noted for the operator, not changed
- [x] The two silver columns marked `personal`; Mapping Documents regenerated and unchanged (2026-12-03 06:40 ET)
- [x] The operator's word to code the masking: "go implement 29" (2026-12-03 06:41 ET)
- [x] Gold views mask a silver column marked `personal` or `sensitive_personal` and each identifier namespace in `masked_identifiers` (one helper in the view renderer; `destination/gold/gold.yaml` holds the mask text and the list); test `test_a_cusip_shows_the_mask_in_the_holding_fact_and_the_security_dimension` fails on the clear value before it (2026-12-03 06:40 ET)
- [ ] ~~Direct mirror reads of the 2 silver columns, the identifier table and the master body~~ deferred to ticket 36: the mirror copies them as stored, and what a consumer reads there needs a mirror or grant change
- [x] Learning → skill: the data-profiling sensitivity row and the security-master line already state it; data-modeling GOLD.md gains the masking rule (2026-12-03 06:40 ET)

## Answer

A CUSIP is processed and stored in full and masked wherever a user sees it: the `data-profiling` sensitivity row and the security-master line state it, and `data-modeling` GOLD.md gains the masking rule. Direct mirror reads are deferred to ticket 36.
