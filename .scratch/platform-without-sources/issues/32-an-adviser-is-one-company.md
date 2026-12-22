# An adviser is one Company

Type: task
Status: open
Owner: claude

## Question

Why is one investment adviser two Companies, and how do the ones already loaded become one?

## Root cause

The merge finds a holder by an identifier's compared form, among values stored as filed. A CRD is compared without its leading zeros.
Form ADV writes it without them; N-CEN writes nine digits with them, and the N-CEN adviser reading stored it so. The two never met: on
the hosted store 1,222 of 19,299 company CRDs are held by two or more Companies, each spelled more than one way (counted 2026-12-22). The
N-CEN person readings store it without zeros: 0 of 820. A broker-dealer number was compared without its hyphen, so no holder was ever
found; its 277 values each have one Company so far.

## Parts

- [x] The N-CEN adviser reading, and the N-CEN fund reading its links start from, store a CRD without its leading zeros:
  `tests/engine/test_ncen_adviser_crd_reading.py`, which failed first with `['000000117'] == ['117']` (2026-12-22 13:03 ET)
- [x] A broker-dealer number is compared as filed (`bd_number` version 2): the case `iapd-adv-custodian-bd` failed first with
  "written 'joins', given 'creates'" (2026-12-22 13:03 ET)
- [x] Only the targets that read them are read again: 5 of 122 identities move for it (`iapd.adv` three, `sec.ncen.adviser`, `sec.ncen.fund`),
  counted against `main`; the new source code moves `sec.ncen.registrant`'s mastering too, whose policy lists it; (2026-12-22 13:03 ET)
- [x] The adviser's records have a new source code, `sec.ncen.adviser.v2`, since the store refuses a changed record key under the old one. On a
  disposable store a record of each code merges beside the other with no error, and Form ADV's value still wins (2026-12-22 13:28 ET)
- [ ] The 1,222 on the hosted store become one Company each. The next load gives each N-CEN adviser a record under its new key, which
  joins the Form ADV Company; the record under the old key keeps the second Company alive until it is retired. Prove the repair on a
  disposable store first, then count again: 0 CRDs held by two Companies
- [x] Learning → skill: exercise-rules, "A holder is found only by the compared form of an identifier" (2026-12-22 13:03 ET)
- [x] Learning → skill: refining-rules, "Merging masters that already exist", from measuring the merge by LEI and name on the hosted
  store: read-only, by outcome, with the names read; a sponsor's GLEIF record was found on a trust's Company (2026-12-22 14:09 ET)
