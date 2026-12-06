# The N-PORT security key placeholder

Status: open
Priority: P1
Type: research

`nport_holding.security_key` has 5,150,160 filled keys and 77.1% resolve to a Security master. Of the 1,180,763 unresolved
holdings, 1,169,603 (99.1%) carry one three-character placeholder key meaning "not available". The other 2,705 keys cover about
11,000 holdings (0.2%). A further 197,709 holdings have a null key, which the test does not count.

Computed from those counts: without the placeholder, 3,980,557 filled keys resolve at 99.7% (11,160 unresolved). Removing the
placeholder alone does not turn the 1.0 test green; the remaining 2,705 keys need their own answer.

Carries PR #2446's ticket 08 part "`nport_holding_security_key` resolves 77.1% of 5,150,160 holdings: find which holdings have no Security master and why" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Should the placeholder be set aside in the silver table (as a non-identifier) rather than tested as an unresolved key, and why do
the 2,705 other keys have no Security master?

## Parts

- [x] Where the placeholder comes from: `sources/sec.nport.security/holding.yaml` builds `security_key` from the CUSIP, else the ISIN, SEDOL, LoanX or FIGI, and nulls a CUSIP only when it is empty, all zeros or all nines (`null_if: ["", "000000000", "999999999"]`). The file's own comment says "A placeholder is no CUSIP", but the not-available text is not in that list, so it becomes the key and no holding with it ever reaches its ISIN, SEDOL, LoanX or FIGI. The series rules in the same source (`series-keys.yaml`, `holding-series.yaml`) already null it. (2026-12-06 17:24 ET)
- [x] The 2,705 other keys, measured on the hosted mirror (counts, `silver.nport_holding` joined to `master_binding` for `sec.nport.security.v2`): 2,701 are 12 characters and start with the FIGI prefix (11,144 holdings), 4 are 9 characters (16 holdings). One period is loaded (the 2026-06-30 quarter). The source rule says a FIGI never creates a Security, so a FIGI no Security holds stays unresolved by design; these are not a mastering fault. Not verified: that each of the 4 short keys is a CUSIP. (2026-12-06 17:24 ET)
- [x] Recommendation: (1) add the not-available text to the CUSIP `null_if` in `holding.yaml`, so such a holding falls through to its ISIN, SEDOL, LoanX or FIGI and is null only when it has none; (2) after the holdings reload, measure the link and declare its share in `silver-holding.yaml` (`inclusion`), expected near the 99.7% floor computed above, since unmatched FIGIs remain; (3) ticket 02 states the rule that a share is declared from a measured resolution. (2026-12-06 17:24 ET)
- [ ] The operator decides (1) and (2). Rule changes need the operator's approval and a reload of N-PORT holdings; configuration only, no code.
- [ ] Apply the approved rule change on its own branch and measure the link on a disposable store from captured files before declaring the share.
- [ ] Learning → skill: data-profiling (a placeholder in an identifier column is nulled in the source rule, not left as a link failure) and data-modeling `GOLD.md`.
