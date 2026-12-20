# Company masters with no name

Type: task
Status: open
Kind: loader issue
Blocked by: none

Read on the hosted store as the catalog reader, 2026-12-20.

169 Company masters have no name, so a question by name never finds them and an answer lists a blank.

**Question asked:** How many company master records have no name? 169; AutoOntology gave the store's own count.

**Cause.** The 169 are the Company masters held in review, and each holds no field. All of them carry a Form ADV filing:
an adviser lists the CIKs it calls its own (Item 1.D(3)), and 238 filings list two or more, among them their funds'.
Each listed CIK became an identifier of the adviser's Company; two CIKs on one Company are an identity conflict, and a
master in conflict publishes no field. 210 of those 238 filings sit on the 169 masters. Without them, 165 of the 169 hold
one CIK and one CRD at most; 4 hold two CRDs (2 of them two CIKs as well), a second cause. No filing that lists several
CIKs sits on an accepted master, so dropping its CIKs creates no second Company. Read on the hosted store as the
catalog reader.

**Decision.** Operator, 2026-12-20 15:11 ET: "Several lend none (Recommended)": a filing lends a CIK only when it lists
one. A filing's full CIK list is kept in its capture; no silver table holds Form ADV filings.

## Checklist

- [x] Read their records: which source made each, and whether it states a name: every one carries a Form ADV filing, and each master holds no field at all (cause above) (2026-12-20 15:24 ET)
- [x] The rule that drops the name named: a master in identity conflict publishes no field (cause above) (2026-12-20 15:24 ET)
- [ ] Fixed or flagged; asked again: after the hosted reload below
- [x] The cause: filings listing several CIKs put several on one Company, which then publishes no field (counts above) (2026-12-20 15:21 ET)
- [x] A filing lends a CIK only when it lists one (cik-count.yaml, cik-pairs.yaml, combine.yaml); `test_a_filing_listing_several_ciks_lends_none` failed first (the filing carried both CIKs), 3 passed after; ADV and mastering tests 26 passed; rules check passes (2026-12-20 15:21 ET)
- [x] A master held for two CIKs is accepted once its filing, read at a higher revision, lends none (`test_an_adviser_held_for_two_ciks_is_accepted_once_its_filing_lends_none`, PostgreSQL) (2026-12-20 15:21 ET)
- [x] A CIK cell of spaces is not read: the truthy test passed it, the column read it as null, and the count stopped the delivery (Tessl, Critical, on #2883). Both CIK readings select with `found` and a trim. `test_the_filing_carries_its_custodians` with a row of spaces failed first (`Reduction column cik must contain exact text`); a filing whose CIK rows are all blank lands with none (`test_a_filing_whose_cik_rows_are_blank_lands_with_none`); 13 ADV tests pass; rules and mapping documents check (2026-12-20 16:16 ET)
- [x] A CIK spelled with and without its zeros is not built for: of the 5,942 CIKs on the hosted store's Form ADV records every one is 10 digits, and no multi-CIK record holds two that differ only by zeros (Tessl, Major, on #2883, answered with these counts) (2026-12-20 16:16 ET)
- [ ] Form ADV reloaded on the hosted store at a raised revision; 165 masters leave review and take their names
- [ ] The 4 masters that hold two CRDs: their cause found and ticketed
- [ ] A Form ADV filing's full CIK list is readable outside its capture (a silver table of the filings), if a reader asks for it
- [x] Learning → skill: data-onboarding, "An identifier a filer states about itself": a record that lists several values of a key its master holds once lends none; data-platform READING, `test`: a row whose text trims to empty is selected out with `found` and a trim (2026-12-20 16:19 ET)
