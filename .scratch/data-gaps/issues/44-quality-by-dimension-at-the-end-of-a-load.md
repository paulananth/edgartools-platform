# A load ends with its data quality by dimension

Status: open

The operator asked (2026-12-26): "add data quality on completeness, and other quality metrics ... data quality audit at
end of loading dimension". Today a check's dimension is only a word in its reason text, so no load can report by it.

- [x] Each check type declares one dimension (silver `TEST_TYPES`, master `DIMENSIONS`); no rules file, spec or record id changes (2026-12-26 14:18 ET; test_quality_is_audited_by_dimension.py)
- [x] `rules quality-audit` reads the runs' kept results and counts each silver table's filled values (2026-12-26 14:18 ET; test_filled_values.py)
- [x] The finish runs it and it never fails a load (2026-12-26 14:18 ET; test_the_finish_audits_quality_and_never_fails_the_load.py)
- [ ] ~~Read on a real load's runs~~ skipped: tests and review are the proof (operator, 2026-12-22)
- [ ] ~~A uniqueness, timeliness or accuracy check where a table needs one~~ skipped: none is declared today; the report says "not measured"
- [x] The report reads every run completed since the load last began, not each part's last one (runs completed before a restart of the load are not counted); an unreadable run or a table that cannot be counted in time is said and the rest is reported; a table no check measured is listed; a built table says its results are not kept: `tests/contracts/test_the_finish_audits_quality_and_never_fails_the_load.py`, `test_quality_audit_reads_on_past_a_bad_run.py`, `tests/storage_adapters/test_filled_values.py` (2026-12-26 16:10 ET)
- [ ] ~~Keeping the check results of built tables~~ skipped: the writer keeps none for a derived table, and the report says so
- [x] Review fixes: the runs come from Bookkeeping's run rows since the load began; tables come from the rules each run froze; a check that tested no row is "not measured"; the column counts have a total time limit. Before the fix no table was ever listed (the steps kept no table): `test_a_declared_target_names_the_tables_its_steps_write`, `test_bookkeeping_runtime.py::test_the_quality_audit_reads_a_run_as_bookkeeping_holds_it` (2026-12-26 16:18 ET)
- [x] "No run found" names each part whose source and target has no run, unknown names included; parts that share a source and target cannot be told apart, so one run counts for all of them: `test_every_run_this_load_completed_is_audited_and_what_is_not_counted_is_said` (2026-12-26 16:22 ET)
- [x] An empty table is "not measured"; the report itself says what it could not count: `test_column_fill_and_a_table_that_was_not_counted_are_said`, `test_the_report_says_what_a_restart_leaves_out` (2026-12-26 16:33 ET)
- [ ] ~~Six checks' `why` names a dimension other than their test type's~~ skipped here: a reworded `why` changes the table spec, which a load refuses until registered again; reword each when its spec next changes
- [x] Learning → skill: data-quality (a dimension is its test type's; the audit), data-operations (the finish) (2026-12-26 14:18 ET)
