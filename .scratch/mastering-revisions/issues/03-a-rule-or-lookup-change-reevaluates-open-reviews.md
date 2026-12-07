# A rule or lookup change re-evaluates the open reviews, in the load, with no forced run

Status: open
Priority: P1
Type: bug
Blocked by: none

## Problem

After the OpenFIGI, N-PORT and ADV rule changes were deployed and the reload finished, three queues were unchanged:
227 Form 4 securities, 118 ADV filings, 19 N-CEN classes (open reviews, records unbound). Measured on the hosted stores
after the reload and its finish (counts only).

## Root cause (five whys, each measured)

1. The records are still unbound: their open reviews were not re-decided after the cause was removed. Each of the 227
   Form 4 tickers is now held by exactly one Security (it was 2 to 4), so the rule would bind them today.
2. They were not re-decided because the Merge Stage never looked at them again. Their records carry revisions of
   2026-12-05 (the forced load) or older; the ADV and N-CEN ones are older still (no revision of 2026-12-07 exists in
   any of the three sources). Today's load added no delivery for them.
3. The Stage skips a file it has merged: `file_key` is a hash of the records' assertion ids alone, and
   `_merge_file` returns `skipped` when `store.file_done(key)`. Re-delivering the same records is a no-op.
4. The assertion id holds the record and its revision, never the rules or the lookup state, so a deployed rule change
   or a change in who holds a ticker changes nothing a re-delivery could show.
5. A waiting record is woken only when an identifier it states gets a golden record (`_release_waiting`). These
   records state none: they link by lookup-only cross-references (`ticker`, `issuer_symbol_id`), so the OpenFIGI mastering
   that fixed the tickers woke nothing. The Change Journal skipping unchanged documents adds a second layer in front.

## Fix to build (generic, in the load, no forced closure)

At the finish, re-evaluate each open `conflicting_identifiers` and `binding_required` review against the current
lookup, and bind the record when its rule now finds exactly one golden record. Test first: a record that went to review
while two Securities held its ticker binds, with no new delivery, once one Security holds it; and a record still held by
two stays in review. Applies to every source whose matching reads cross-references.

## Parts

- [ ] Test first: the two cases above, failing on `main`.
- [ ] The finish re-evaluates open reviews; the counts of bound and still-open are in its output.
- [ ] Run it on the hosted stores: the 227, 118 and 19 are read back by count (each bound or declared with its reason).
- [ ] Learning → skill: `skills/mdm-engineering` (a waiting record is re-decided when the lookup it reads changes, not only when an identifier it states arrives) and `skills/data-operations` (a reload does not re-merge unchanged records; the finish does).
