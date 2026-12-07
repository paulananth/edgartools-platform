# A filing found by another entity's LEI or CRD binds nowhere: decide the rule

Status: open
Priority: P3
Type: decision

Owner decided in ticket 11 (operator, "accept recommendation"): a mastering rule. 95 custody filings sit in the mastering stage with two
open reviews, `binding_required` and `conflicting_identifiers`. None has its own CIK on any master. 59 state an LEI a GLEIF master holds
(44 with another CIK, 15 with none), 36 a CRD another feed's master holds. Measured on the hosted stores, counts only. The feed holds
118 open `conflicting_identifiers` reviews over 37,174 stage records; custody names 95 of them. Gold is not blocked (the custody link
declares 0.98, 99.53% resolve).

## Question

When a filing's lookup LEI or its CRD reaches a master with another CIK, should it (a) bind to that master, (b) create its own master by
its CIK, or (c) stay in review for a steward?

## Parts

- [ ] Prove the mechanism on a real case, end to end: replay the 30 captured records with the masters that hold their LEI and CRD on a disposable store; read which identifier each review compares, and why the 15 (LEI master with no CIK) and the 36 (CRD holder) are held.
- [ ] Read the other 23 of the 118 open reviews the same way (custody does not name them), so the rule fits the whole feed.
- [ ] The operator picks (a), (b) or (c) with the evidence; the rule change is written and tested (a test that fails before it), by configuration where the rules language can say it.
- [ ] Learning → skill: the rule's line in `skills/mdm-engineering/CROSS-REFERENCE.md`, or none.
