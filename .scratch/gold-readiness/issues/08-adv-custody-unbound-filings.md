# The ADV custody filings with no filings master

Status: resolved
Priority: P2
Type: research

95 of 20,340 distinct filings in `adv_custody` have no `iapd.adv.filings.v2` master. They are not in the set-aside table and lie
inside the bound id range; the ids have the same shape as the bound ones. The other `fund_*` filing links show the same small
tail (the 22 near-complete links resolve 98.9% to 99.98%, PR #2446). Measured on the hosted mirror; counts only.

Carries PR #2446's ticket 08 part "95 of 20,340 ADV custody filings have no `iapd.adv.filings.v2` master: find whether the filings feed omits them" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Does the filings feed omit these 95 filings, or does the custody feed carry filings from another period or form?

## Parts

- [x] The 95 by period (mirror, counts only): 2026-03 18, 2026-06 12, 2026-07 15, 2026-08 10, 2026-09 15, 2026-10 8, 2026-11 17. Only the 2026-03 and 2026-06 captures are on this machine; the 95 are spread over seven periods. (2026-12-06 18:56 ET)
- [x] The filings feed lists them where a capture is held: 30 of the 95 are in the captured filings base files (named, with a CRD and a SEC file number), and every custody filing of the 2026-03 and 2026-06 captures (9,722 and 1,864) is in the same period's filings base file, so the feed does not omit them and no filing id repeats across periods. They are in no binding under any source and not in `set_aside`. 24 of the 30 carry an LEI (80%, against 20% of all filings): the lead, not confirmed. The reason a filing is held back is in the hosted mastering store's held-back records, which the mirror does not carry. (2026-12-06 18:56 ET)
- [x] Decision: no spec change. The link declares 0.98 and 99.53% resolve, so its test passes. The open question, why 95 listed filings with an LEI are held back, needs a read of the hosted held-back records (a read-only look at `mastering_deferred`, counts by reason) and is the one follow-up, owned by mastering, not by Gold. (2026-12-06 18:56 ET)
- [x] Learning → skill (2026-12-06 18:56 ET): `skills/data-quality/SKILL.md`, "Every link resolves": a small unresolved tail is measured by period and by what sets it apart, and its reason is read from the held-back records before a share is declared.
