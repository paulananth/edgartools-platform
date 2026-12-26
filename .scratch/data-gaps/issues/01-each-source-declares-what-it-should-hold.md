# Each source declares what it should hold, and a load says what is missing

Type: task
Status: resolved
Kind: loader issue
Blocked by: none

The root cause of tickets 03, 04, 06, 07, 08 and 09, by five whys. The second answer has its own cause too, ticket 02. Read on the hosted store as the catalog reader, 2026-12-20.

1. **Why do answers miss data?** The files are not in the store. The loads read every file they were given (13F holdings: 52 of 52), so the loss is before the load.
2. **Why were the files not given?** Some were never captured (history before the first daily capture, and July to November 2026); some sit in a capture place the load did not read; one input is read by no load job.
3. **Why were they never captured?** A source was accepted on its first capture with history left to a later ticket ([13F filings](../../source-parity/issues/05-sec-thirteenf-filings.md): "older history tracked in ticket 25"), and each daily capture is started by hand ([the schedule](../../source-parity/issues/33-capture-schedule-on-the-mac.md) is open). The last daily folder is 2026-12-04.
4. **Why did nothing say so?** A check compares a load with the folders its patterns find. A pattern that finds nothing is nothing to load, so a load of 52 files out of 318,788 filings is green.
5. **Why can no check do better?** No source states what it should hold: no `inputs.yaml` or `capture.yaml` names a first period or a cadence, so "complete" cannot be computed. **This is the root cause.**

**Question asked:** The audit's `no captured folder` and `input no load takes`; no question, since a period never captured leaves no row to ask about.

## Checklist

- [x] Each source's inputs state their coverage: the first period and how often one is published, beside the folder pattern; one shared reading of it for every source, no date in code: declared once for each captured folder, in the `capture.yaml` of one source that reads it (8 folders), since several sources read one folder; read by `capture_coverage.py`. `tests/contracts/test_a_missing_period_is_named.py`, 15 pass; written before the module, so all failed first (2026-12-20 20:30 ET)
- [x] Readiness names each expected period with no complete folder in the capture place, and the load stops on one: `load_jobs.begin` runs once before a load and before a prerequisite check; a period a ticket holds is printed and the load goes on (2026-12-20 20:30 ET)
- [x] The gap audit reports the same list, from the same reading: `period not captured`, with `--captures` (2026-12-20 20:30 ET)
- [x] An onboarded source is not accepted until its declared coverage is captured, or the operator's word for less is recorded in its file: data-operations OPERATIONALIZE and data-onboarding LOAD (2026-12-20 20:30 ET)
- [x] Proved on one source with a period removed: the check names it; with it restored, the check passes: 13F information tables, the real rules and a scratch place: 2026-12-09 removed, exit 2 naming it and no load marked; restored, exit 0 (2026-12-20 20:30 ET)
- [x] The due periods no ticket holds are in the captures place, with the operator's word for the provider requests ("It no just run it once", 2026-12-22): one run captured 2026-12-21 for company submissions, 13F tables and company facts, and insider filings for the 11 business days from 2026-12-07. Read afterwards with `capture_coverage.py` on the Mac's captures: 10 families, no due period missing without a ticket (2026-12-22 09:27 ET)
- [x] No period is expected whose folder every load leaves out (review finding; insider filings of 2026-11-30 could never be held): `test_no_period_is_expected_whose_folder_every_load_leaves_out` failed first (`[('sec.ownership', '20261130')] == []`) (2026-12-20 20:33 ET)
- [x] A load is held only to the families of the inputs it takes (review finding): `test_a_load_is_held_only_to_the_families_of_the_inputs_it_takes` failed first (a load of one input was asked for `bed/daily-*` too), passes with the fix; on the hosted captures place the `filing` load is asked for company submissions alone (2026-12-22 08:29 ET)
- [x] A ticket can hold a publication that is too old, until the ticket's last day (review finding): `test_a_ticket_holds_a_publication_too_old_only_until_its_last_day` failed first (`None` for the ticket), passes with the fix (2026-12-22 08:29 ET)
- [x] A coverage with a month 13, a day 31 of November, or `due_days` that is text, negative or true is refused (review finding): six cases failed first (`DID NOT RAISE`), pass with the fix (2026-12-22 08:29 ET)
- [x] A long history's folders are read 16 at a time (review finding): `test_a_long_history_is_read_side_by_side` failed first (`BrokenBarrierError`), passes with the fix; the 133 tests of the files that use these scripts pass (2026-12-22 08:29 ET)
- [x] A capture that ends states its `last` period, and one capture file states the coverage of each folder it writes (the 13F managers' lists of October and November, and GLEIF's two files, came with main): `test_a_capture_that_ends_expects_nothing_after_its_last_period`, `test_one_capture_file_states_the_coverage_of_each_folder_it_writes` and `test_every_captured_family_a_load_finds_by_pattern_states_its_coverage` failed first (two extra days; `TypeError: unhashable type: 'list'`; the two folders with no coverage), pass with the fix (2026-12-22 08:33 ET)
- [x] A load is not held to dated folders it never reads (review finding: `company-named` takes `named-*` alone and was asked for the business days): the `other` case of `test_a_load_is_held_only_to_the_families_of_the_inputs_it_takes` failed first (`['ward/daily-*']` for `[]`), passes with the fix (2026-12-22 08:38 ET)
- [x] The five adviser months and four insider days the bucket held are on the Mac: 3,291 files, each equal to its receipt's checksum (2026-12-22 08:38 ET)
- [x] The N-CEN inputs name their folders by a pattern, and a folder is dated by its file name (`delivered`), so a quarter captured later is loaded: `test_each_captured_quarter_is_a_delivery_named_after_its_folder` failed first (`sec.ncen-datasets` quarters were listed by name; a folder with no `delivery.json` stopped the load) (2026-12-25 21:18 ET)
- [x] Learning → skill: data-onboarding LOAD (capture), data-operations OPERATIONALIZE, data-gap-audit (2026-12-20 20:30 ET); and "Where retained files are": a folder dated by its file name needs no `delivery.json`
