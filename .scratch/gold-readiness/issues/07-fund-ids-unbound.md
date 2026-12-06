# Fund ids that no fund feed binds

Status: resolved
Priority: P1
Type: research

`fund_feeder_link.fund_id` has 13,361 distinct ids, of which 596 bind under `iapd.adv.fund.v1` and 12,765 do not.
`fund_other_name.fund_id` has 17,883 distinct ids: 3,549 bound, 14,334 unbound. The unbound ids have the same shape as the
bound ones, appear in no other Silver table (not `private_fund_report`, not the N-CEN fund ids, which have a different shape),
and have no master under any source. `iapd.adv.fund.v1` holds 124,144 bindings and `private_fund_report` holds 122,541
distinct fund ids. (Measured on the hosted mirror, counts only.)

The child tables reference fund ids the fund feed does not list. Is the feed's period narrower than the child tables', or is
the id shape bound elsewhere?

Carries PR #2446's ticket 08 part "`fund_feeder_link_fund_id` and `fund_other_name_fund_id`: find why the fund ids have no master (mastering or classification) before declaring any share" (`.scratch/gold-warehouse/issues/08-gold-link-tests-declare-their-measured-share.md`, on branch `claude/gold-link-inclusion`, not yet on `main`).

## Question

Which feed should list these fund ids, over which periods, and does any captured file already show them?

## Parts

- [x] Period coverage from the captured files (`iapd.adv`, 2026-03 and 2026-06 bulk files, counts only, no provider request): the fund feed's fund listing (Schedule D 7.B(1) and 7.B(2)) holds 113,708 and 36,949 fund ids. The feeder rows' `Fund ID` (7.B(1)A.7) is the master fund the feeder invests in, not the row's own fund (the row's fund is its `ReferenceID`): 240 of 13,615 and 23 of 2,686 feeder rows name a fund their own filing lists. The other-name rows' `Fund ID` (7.B(1)A.6(b)) is another id the fund is known by. (2026-12-06 18:22 ET)
- [x] The unbound ids in another period: 11,745 of 12,108 feeder fund ids (2026-03) and 2,097 of 2,170 (2026-06) are listed in no period of the fund listing; for other names 13,133 of 16,067 and 2,308 of 3,092. A master fund or other id that no adviser reports is never listed, so the feed's coverage and the mastering binding are not at fault. (2026-12-06 18:22 ET)
- [x] Owner: the child tables' scope. The link was declared as if `fund_id` were the row's own fund. Kept as a link that resolves when some adviser lists that fund, and declared at the measured row share (mirror: 1,316 of 27,044 feeder rows = 4.9%, floor 0.04; 10,547 of 38,732 other-name rows = 27.2%, floor 0.25) in `silver-fund_feeder_link.yaml` and `silver-fund_other_name.yaml`. (2026-12-06 18:22 ET)
- [x] Learning → skill (2026-12-06 18:22 ET): `skills/data-profiling/SKILL.md`, links row: a column naming another entity than its row's own is measured against the parent's listing across periods and declared at that share. Was: data-profiling (a child reference to a parent key that the parent feed never lists) and data-operations
  (period coverage check before a link's share is declared).
