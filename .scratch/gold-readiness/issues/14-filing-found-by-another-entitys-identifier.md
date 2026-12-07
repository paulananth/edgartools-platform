# A filing whose identifiers reach two masters waits in review: decide the rule

Status: open
Priority: P3
Type: decision

Owner decided in ticket 11 (operator, "accept recommendation"): a mastering rule. 95 custody filings sit in the mastering stage with two
open reviews, `binding_required` and `conflicting_identifiers`. Each states identifiers that reach two different masters: 59 list CIKs
(Item 1.D(3), an adviser's own and its funds' or affiliates') that 2 or more masters hold, 36 state a CIK held by one master and a CRD
held by another. All 118 open `conflicting_identifiers` reviews of the feed (37,174 stage records) fit the two groups, 72 and 46. The
LEI plays no part. Measured on the hosted stores, counts only. Gold is not blocked (the custody link declares 0.98, 99.53% resolve).

## Question

When a filing's identifiers reach two masters, should it (a) bind to the master its CRD names (the adviser's identity, per the source
file's own rule), (b) create its own master by its CRD, or (c) stay in review for a steward, as now?

## Parts

- [x] The mechanism and its two groups read on the real hosted data: 118 of 118 open reviews are 72 CIKs on 2+ masters and 46 a CRD master that differs from the CIK master. (2026-12-07 06:58 ET)
- [x] A test on the real policy through the Merge Stage (2026-12-07 08:31 ET: the CRD-versus-CIK case failed before the rule (`assert None == '<master id>'`, the filing unbound) and the CIKs-on-two-Companies case passes before and after) (the PG16 harness of `tests/integration/test_adv_cik_join.py`), one case per group: the existing test covers CIKs on two Companies; add a CRD held by one Company and a CIK by another.
- [x] The operator picked (c) for the CIK lists and (a) for a CRD that differs from the CIK's master ("accept recommendation", "Yes", 2026-12-07); the rule is `on_conflict: first` on `iapd-adv-crd`, version `2026-12-07.crd-first`, with the step-3 test and the company Mapping Document updated. It reaches the hosted store only through `rules deploy` and a mastering rerun, which need the operator's word. (2026-12-07 08:31 ET)
- [x] Deployed (2026-12-07 08:56 ET, operator: "Can you deploy the rules"): `rules deploy` as the rules deployer added the policy of `main` at `70a093f0`/`2a28a3ecd` (digest `8532852b07f1...`) to the hosted policy table. It applies to a run whose files carry the same policy; a mastering rerun is what moves the reviews.
- [ ] The mastering rerun and its read-back (needs the operator's word, with the reload): the 46 CRD-versus-CIK reviews of the 118 leave review, the 71 CIK lists whose CRD names no master stay, and the one CIK list whose CRD names a Company that holds one of its CIKs binds by the CRD.
- [x] Learning → skill (2026-12-07 08:31 ET): `skills/mdm-engineering/CROSS-REFERENCE.md`, Examples (the filing's CRD-first rule).
