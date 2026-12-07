# Why 95 listed ADV filings are held back from the filings master

Status: resolved
Priority: P3
Type: research

Found by ticket 08. 95 filings that `adv_custody` names are in no `iapd.adv.filings.v2` binding and not in `set_aside`; 30 of them are in
the captured filings base files, named, with a CRD and a SEC file number, and 24 of those 30 carry an LEI (80%, against 20% of all
filings). Gold is not blocked: the custody link declares 0.98 and 99.53% resolve.

## Question

What reason does the mastering store hold for these filings, and is the LEI the cause?

## Parts

- [x] Read the hosted mastering store, read-only as `ops_reader` after its grants were restored (ticket 13), counts only: `mastering_deferred` holds no `iapd.adv.filings.v2` row, so the 95 are not set aside. All 95 are in the stage (`mastering_record`, `iapd.adv.filings.v2`), none has a binding of any source, and each has two open reviews, `binding_required` and `conflicting_identifiers`. Their identifiers are a CIK and a CRD (95 of 95), none an LEI, and no record carries an LEI in the stage column, so the LEI is not the cause: a CIK or CRD is already on another master. The feed holds 118 open `conflicting_identifiers` reviews over 37,174 stage records and 37,056 bound; 95 of the 118 are named by `adv_custody`. (2026-12-07 06:42 ET)
- [x] Root cause (read-only counts on the hosted stores, 2026-12-07 06:58 ET): the LEI is not the key. The filing's LEI is the cross-reference `adv_lei` (62 of 95), lookup only. Each of the 95 states identifiers that reach two different masters, which the merge sends to review as `conflicting_identifiers` (the rule the ADV CIK-join test states): 59 list CIKs (Item 1.D(3)) that 2 or more masters hold, 36 state one CIK held by one master and a CRD held by another. All 118 open `conflicting_identifiers` reviews of the feed fit the same two groups (72 and 46). This corrects the first reading of this part, which compared a CIK list as one value.
- [ ] ~~Prove the mechanism: replay the 30 of the 95 held in the captured base files through mastering on a disposable store~~ deferred to ticket 14: it needs the GLEIF, N-CEN and company feeds loaded beside the filings, and it belongs with the rule decision.
- [x] Owner decided (2026-12-07 06:55 ET, operator: "accept recommendation"): a mastering rule owns it, since the open question is whether a filing found by another entity's LEI or CRD binds to that master or creates its own by CIK. Carried by ticket 14; no rule changes here.
- [x] Learning → skill (2026-12-07 06:55 ET): `skills/mdm-engineering/CROSS-REFERENCE.md`, "Where an identifier's value comes from, and why a record is held back" (the authority and sources, the review reasons, and reading them by counts).
