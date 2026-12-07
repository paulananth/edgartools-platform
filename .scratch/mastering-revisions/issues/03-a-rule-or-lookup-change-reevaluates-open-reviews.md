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

## Fix (in the Merge Stage, no command and no finish step)

- A waiting record is indexed by the cross references it reads as well as the identifiers it states, so an identifier
  arriving at a golden record wakes it.
- The identifiers a golden record gives up count as changed, so a reused ticker that one Security drops wakes the record in review.
- A woken record's `conflicting_identifiers` review is closed before it is decided again (the rule reopens it where it still
  conflicts), and a record that binds closes it.
- `file_key` holds the merge policy digest: the same records under other rules are a new file, so a rule change reaches records
  the Change Journal passes again (the journal's identity holds the part of the policy that acts on the source).

## Parts

- [x] Test first: `tests/integration/test_reevaluated_reviews.py::test_a_record_in_review_for_a_reused_ticker_binds_when_one_security_gives_the_ticker_up` failed on the old Stage with `None == <the Security's golden record>` (the Form 4 record stayed unbound); `tests/storage_adapters/test_mastering.py::test_the_same_records_under_other_rules_are_merged_again_and_under_the_same_rules_are_not` failed with `assert not True` (the file was skipped); both pass now (2026-12-07 18:04 ET)
- [x] The Merge Stage wakes by cross references and by given-up identifiers, closes the conflict of a record that binds, and keys a file by the policy digest (`merge.py`, `store.py`); the mastering adapter tests pass on PostgreSQL and MySQL (2026-12-07 18:04 ET)
- [x] The versions of `form4-security-ticker` and `ncen-class-ticker` are `2026-12-07.decided-again-by-its-lookup`: the rules now decide a record again when its lookup changes, and the Change Journal passes the documents of these two rules again; `rules mapdoc check` passes (2026-12-07 18:50 ET)
- [ ] After the image is deployed, a load of the sources whose records are stranded (nothing wakes a record whose lookup changed before this fix) re-decides them; run it on the hosted stores: the 227, 118 and 19 are read back by count (each bound or declared with its reason).
- [ ] Learning → skill: `skills/mdm-engineering` (a waiting record is re-decided when the lookup it reads changes, not only when an identifier it states arrives) and `skills/data-operations` (a reload does not re-merge unchanged records; the finish does).
