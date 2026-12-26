# A load ends with its data quality by dimension

Status: open

The operator asked (2026-12-26): "add data quality on completeness, and other quality metrics ... data quality audit at
end of loading dimension". Today a check's dimension is only a word in its reason text, so no load can report by it.

- [x] Each check type declares one dimension (silver `TEST_TYPES`, master `DIMENSIONS`); no rules file, spec or record id changes (2026-12-26 14:18 ET; test_quality_is_audited_by_dimension.py)
- [x] `rules quality-audit` reads the runs' kept results and counts each silver table's filled values (2026-12-26 14:18 ET; test_filled_values.py)
- [x] The finish runs it and it never fails a load (2026-12-26 14:18 ET; test_the_finish_audits_quality_and_never_fails_the_load.py)
- [ ] Read on a real load's runs
- [ ] A uniqueness, timeliness or accuracy check where a table needs one (none is declared today)
- [x] Learning → skill: data-quality (a dimension is its test type's; the audit), data-operations (the finish) (2026-12-26 14:18 ET)
