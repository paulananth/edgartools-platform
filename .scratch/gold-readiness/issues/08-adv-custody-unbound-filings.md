# The ADV custody filings with no filings master

Status: open
Priority: P2
Type: research

95 of 20,340 distinct filings in `adv_custody` have no `iapd.adv.filings.v2` master. They are not in the set-aside table and lie
inside the bound id range; the ids have the same shape as the bound ones. The other `fund_*` filing links show the same small
tail (the 22 near-complete links resolve 98.9% to 99.98%, PR #2446). Measured on the hosted mirror; counts only.

Carries PR #2446's ticket 08 part "95 of 20,340 ADV custody filings have no `iapd.adv.filings.v2` master: find whether the filings feed omits them" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Does the filings feed omit these 95 filings, or does the custody feed carry filings from another period or form?

## Parts

- [ ] Count the 95 by filing period and form from the custody and filings captures already on the machine (counts only).
- [ ] Check whether the filings feed lists them in another capture or period.
- [ ] Decide: set aside with a reason, or declare the measured share on the link (PR #2446's 0.98 for custody already covers
  98.9%; 99.53% of filings resolve). The operator decides; record the recommendation here.
- [ ] Learning → skill: data-profiling and data-quality (a small orphan tail is measured and set aside with its reason).
