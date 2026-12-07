# Why 95 listed ADV filings are held back from the filings master

Status: open
Priority: P3
Type: research

Found by ticket 08. 95 filings that `adv_custody` names are in no `iapd.adv.filings.v2` binding and not in `set_aside`; 30 of them are in
the captured filings base files, named, with a CRD and a SEC file number, and 24 of those 30 carry an LEI (80%, against 20% of all
filings). Gold is not blocked: the custody link declares 0.98 and 99.53% resolve.

## Question

What reason does the mastering store hold for these filings, and is the LEI the cause?

## Parts

- [x] Read the hosted mastering store, read-only as `ops_reader` after its grants were restored (ticket 13), counts only: `mastering_deferred` holds no `iapd.adv.filings.v2` row, so the 95 are not set aside. All 95 are in the stage (`mastering_record`, `iapd.adv.filings.v2`), none has a binding of any source, and each has two open reviews, `binding_required` and `conflicting_identifiers`. Their identifiers are a CIK and a CRD (95 of 95), none an LEI, and no record carries an LEI in the stage column, so the LEI is not the cause: a CIK or CRD is already on another master. The feed holds 118 open `conflicting_identifiers` reviews over 37,174 stage records and 37,056 bound; 95 of the 118 are named by `adv_custody`. (2026-12-07 06:42 ET)
- [x] Root cause so far (read-only, counts, 2026-12-07 06:51 ET): the LEI is not the conflicting key. The filing states it as the cross-reference `adv_lei` (62 of 95), lookup only: the Company LEI contract's sources are the GLEIF feed, the custodians feed and N-PORT registrants, not the filings feed, and the active rules carry only `lei yields_to cik`. Each of the 95 states a CIK and a CRD; 59 have neither on any master, 36 have the CRD on one master and no CIK. No master holds two of their identifiers, so no pair of masters conflicts by the data read. Not explained: the one place that opens `conflicting_identifiers` compares an `lei` identifier a record states, and these records state none.
- [ ] Settle that: replay the 30 of the 95 held in the captured base files through mastering on a disposable store and read which identifier the review compares (a real case, end to end).
- [ ] Decide the owner (mastering rule, source rule or none) and record the recommendation here. Recommendation: a mastering rule owns it, since the conflict is two masters claiming one identifier; read which namespace conflicts for the 118 and whether the other master is a duplicate. The operator decides.
- [ ] Learning → skill: none, or the line the finding changes.
