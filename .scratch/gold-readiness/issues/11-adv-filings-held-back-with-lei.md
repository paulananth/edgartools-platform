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
- [x] Root cause so far (read-only, counts, 2026-12-07 06:51 ET): the LEI is not the conflicting key. The filing states it as the cross-reference `adv_lei` (62 of 95), lookup only: the Company LEI contract's sources are the GLEIF feed, the custodians feed and N-PORT registrants, not the filings feed, and the active rules carry only `lei yields_to cik`. Each of the 95 states a CIK and a CRD; 59 have neither on any master, 36 have the CRD on one master and no CIK. No master holds two of their identifiers, so no pair of masters conflicts by the data read. Not explained: the one place that opens `conflicting_identifiers` compares an `lei` identifier a record states, and these records state none.
- [x] The 95 split two ways on the hosted stores (read-only counts, 2026-12-07 06:53 ET): 59 state an LEI (`adv_lei`) that a GLEIF master holds, 44 of them a master with another CIK and 15 a master with no CIK, and 3 an LEI no master holds; 36 state a CRD another master holds (30 with no LEI, 3 with an LEI on a master, 3 with an LEI on none); 3 have no LEI and no CRD holder. None of the 95 has its own CIK on any master. So the records are found by an identifier that names another entity's master (the affiliate's LEI the source file warns of, or a CRD held from another feed) and their own CIK finds nothing, which is where the two open reviews sit. The 15 whose LEI master has no CIK and the 36 CRD cases are not a CIK clash, so the mechanism is not proven for them.
- [ ] ~~Prove the mechanism: replay the 30 of the 95 held in the captured base files through mastering on a disposable store~~ deferred to ticket 14: it needs the GLEIF, N-CEN and company feeds loaded beside the filings, and it belongs with the rule decision.
- [x] Owner decided (2026-12-07 06:55 ET, operator: "accept recommendation"): a mastering rule owns it, since the open question is whether a filing found by another entity's LEI or CRD binds to that master or creates its own by CIK. Carried by ticket 14; no rule changes here.
- [x] Learning → skill (2026-12-07 06:55 ET): `skills/mdm-engineering/CROSS-REFERENCE.md`, "Where an identifier's value comes from, and why a record is held back" (the authority and sources, the review reasons, and reading them by counts).
