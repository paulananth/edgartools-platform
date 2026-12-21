# 13F holdings are a sample, and the filing records stop in July

Type: task
Status: open
Kind: missing data, loader issue

Read on the hosted store as the catalog reader, 2026-12-20. For the quarter ended March 2026, 9,005 holdings reports are listed and 10 have their holdings. Filing records run at about 7,650 in the month a quarter's reports fall due, and 446 for August 2026: 8,838 managers for the March quarter, 2,027 for June, 184 for September.

**Why:** the daily capture of holdings tables was run for five dates, and the manager records come from the company capture, which holds four dates after the bulk list of mid-July.

## Checklist

- [x] The operator's word (2026-12-20): "13f load authorised", read as the provider requests a 13F capture needs and the hosted load (2026-12-20 22:15 ET)
- [x] A holdings table whose extension is in capitals is taken (2026-12-20 22:15 ET): it stopped the first date. `test_a_holdings_table_is_taken_whatever_the_case_of_its_extension[HOLDINGS.XML]` failed first: `ValueError: A named document has no response body`
- [x] The managers' own filing lists are captured by the day's form index (2026-12-20 22:15 ET): `sec.thirteenf.filings/capture.yaml`, forms 13F-HR, 13F-NT and their amendments. `test_the_filing_list_of_each_manager_that_filed_a_13f_is_taken_and_of_no_other_company` failed first: `ValueError: sec.thirteenf.filings has no capture file`
- [x] A refused request names the status the SEC gave (2026-12-20 22:27 ET): two dates stopped with "did not return 200", which hid whether it was a rate refusal or a missing file. `test_a_refused_request_names_the_status_the_provider_gave[429]` failed first: `AssertionError: Regex pattern did not match`
- [ ] ~~Captured into the bucket~~ deferred to this ticket's next part: the operator's word (2026-12-20), "do not use aws for hosted loads use mac", so the load reads this machine's captures
- [x] A capture asks again after the SEC's server failed or was busy (2026-12-21 09:56 ET): 21 dates stopped on one 502 or 504 each. `test_a_server_error_or_busy_answer_is_asked_again[504]` failed first: `TypeError: sec_get() got an unexpected keyword argument 'wait'`
- [x] A holdings report whose table the SEC does not give is counted as missing and its date goes on (2026-12-21 10:17 ET): three dates stopped on one such report each (2026-07-24 took 276 of 278). Why the table is lacking was not read: no request was made for it. `test_a_holdings_report_whose_table_cannot_be_had_is_counted_and_the_date_completes` failed first: `ValueError: A named document has no response body; the date remains incomplete`
- [x] Every server error is asked again, and an answer cut off is "no whole answer" (Tessl on #2904): `test_a_server_error_or_busy_answer_is_asked_again[507]` failed first (`ValueError: Provider answered 507`) (2026-12-21 10:17 ET)
- [x] A report whose listing names two tables stops its date even when the SEC gives only one (Tessl on #2905): `test_a_report_that_lists_two_tables_stops_the_date_even_when_one_cannot_be_had` failed first (`Failed: DID NOT RAISE <class 'ValueError'>`); the missing count and the next report taken are tested (2026-12-21 10:35 ET)
- [x] A file a worker refuses is named in the run's error (2026-12-21 11:35 ET): the holdings load stopped with a `TypeError` that hid the file. `test_a_refused_document_crosses_processes_whole` failed first (`TypeError: SourceRejected.__init__() missing 1 required positional argument: 'detail'`), and `test_a_provider_that_gave_no_answer_crosses_processes_whole` (the same `TypeError`, for `status`); `test_a_refusal_names_its_document` holds the name
- [x] A capture is read before its load (2026-12-21 11:35 ET; the operator, 2026-12-21: "add this check to the skill"): `capture_reads.py`, in data-operations HOSTED-LOADS. On this machine 1 of 22,210 holdings files is refused (its last closing tag is missing)
- [x] The daily capture reads each day it completes and counts what the load cannot read (2026-12-21 11:37 ET): `test_a_captured_day_says_how_many_of_its_reports_the_load_cannot_read` failed first (`KeyError: 'refused'`)
- [x] The one broken file was filed that way (2026-12-21 11:42 ET): the SEC gave the same bytes a second time. Its 104 rows are whole and only the last closing tag is missing
- [x] A document its provider filed broken is set aside by its content and a reason, and the load says so (2026-12-21 11:42 ET): `test_the_broken_document_is_left_out_and_said_and_the_rest_is_loaded` failed first (`AssertionError`: both documents were in the bundle)
- [x] A document every bundle reads is set aside too, and one asked for by name gives its reason (the Spec review, 2026-12-21 11:49 ET): `test_a_document_every_bundle_reads_is_left_out_too` (`AssertionError`: both were in the bundle) and `test_a_set_aside_document_asked_for_by_name_gives_its_reason` failed first
- [x] The run that stopped on the document is abandoned, so the next load does not take it up (2026-12-21 11:49 ET): Bookkeeping says `abandoned`
- [x] A filing ranks by its day, not by when it was captured (2026-12-21 11:54 ET): the Securities load stopped with "contradictory publications" because five days, captured side by side, stated two revisions between them; and an April day captured in December outranked November. `test_a_day_captured_late_ranks_by_its_day_below_the_newer_day_the_store_holds` failed first (`assert ['daily-20261204', ...] == ['daily-20260409', ...]`)
- [x] The load refuses, before its first step, a capture that would stop it half way, and says what to do (2026-12-21 12:02 ET; the operator, 2026-12-21: "fix the skill and make it intelegent"): `test_a_document_no_load_can_read_refuses_it_and_says_what_to_do` failed first (`assert 0 == 2`). On this machine the 13F captures (169 folders) took 81 s, and 2 s the second time; every source (178 folders) took 141 s of the 600 s its step may take
- [x] Each bundle of one delivery publishes at its own revision step (operator, 2026-12-21: "yes go with each bundle its own revision step") (2026-12-21 15:41 ET): the Securities load stopped on 2026-05-14, the first day of two bundles, because both bundles shared one revision and a security many filers report came out of each with other content. `test_each_bundle_of_a_delivery_is_given_its_own_revision_step` failed first (`TypeError: Loader.load() got an unexpected keyword argument 'bundle_step'`) and `test_a_revision_on_the_time_scale_steps_each_bundle_by_one_second` (`assert None == '100000'`). On a disposable store that day's 767 documents stopped at bundle 2 with "contradictory publications" without the step, and with it bundle 2's 255 loaded and bundle 1's 512 were already loaded
- [ ] The Securities load resumed on the hosted store from this machine, with the step
- [ ] The Securities that the days loaded on 2026-12-21 name (April, ranked by capture time): counted, and loaded again in date order if a newer spelling is hidden
- [ ] The stopped holdings load is resumed without that document
- [ ] ~~Read a table whose last closing tag alone is missing, so its 104 rows are kept~~ deferred to ticket 16, a part of its own once the operator asks for it: it changes how every holdings file is read, so all of them would load again
- [ ] Captured on this machine: the holdings filed April to May, July to August and October to November 2026, and the lists of the managers that filed in October and November; each date's files equal its index
- [ ] Loaded on the hosted store from this machine: filing records, then the Securities, then the holdings; counts equal the files
- [ ] Holdings against listed reports for the March, June and September quarters, and what is still lacking
- [ ] The daily run captures both, so the next quarter needs no backfill
- [ ] AutoOntology answers a manager's largest holdings and a quarter-to-quarter change, equal to the store
- [ ] Learning → skill: data-operations HOSTED-LOADS, "Read the capture before its load"; data-operations SKILL.md, "A changed publication needs a new revision": a delivery of several bundles steps each bundle
