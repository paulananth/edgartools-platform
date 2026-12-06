# Fund ids that no fund feed binds

Status: open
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

- [ ] Period coverage of each feed (`iapd.adv.fund` and the child feeds) from the captured files on the machine: the first and last
  period per feed, counts only. No provider request.
- [ ] Check whether the unbound ids appear in any captured file of the fund feed for another period (counts by period).
- [ ] Decide the owner: the fund feed's coverage, the mastering binding, or the child feed's scope. The operator decides; record
  the recommendation here.
- [ ] Learning → skill: data-profiling (a child reference to a parent key that the parent feed never lists) and data-operations
  (period coverage check before a link's share is declared).
