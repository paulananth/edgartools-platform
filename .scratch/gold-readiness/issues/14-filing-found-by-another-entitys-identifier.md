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
- [ ] A test on the real policy through the Merge Stage (the PG16 harness of `tests/integration/test_adv_cik_join.py`), one case per group: the existing test covers CIKs on two Companies; add a CRD held by one Company and a CIK by another.
- [ ] The operator picks (a), (b) or (c) with this evidence; the rule change is written and tested (a test that fails before it), by configuration where the rules language can say it.
- [ ] Learning → skill: the rule's line in `skills/mdm-engineering/CROSS-REFERENCE.md`, or none.
