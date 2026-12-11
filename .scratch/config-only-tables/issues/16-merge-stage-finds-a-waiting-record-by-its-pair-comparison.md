# The Merge Stage finds a waiting record by the identifier its pair comparison names

Type: task
Status: resolved
Blocked by: 15

## Question

The Merge Stage's record table kept one source's identifier: an `lei` column, filled from every record's LEI and read by
`store.name_pairs` to find the waiting records a name rule pairs. A second pair of sources matched on another identifier
could not use it. The operator ruled on 2026-12-11: "make it generic".

## Answer

`mastering_record.match_value` holds, for a record of a source a name rule joins, its value of the identifier that
rule's pair comparison names (`identifier_namespace`); other records hold none. `store.name_pairs` finds the waiting
records by it.

An existing store keeps its old column until its owner renames it once; a fresh store is created with the new one.
On PostgreSQL:

```sql
alter table mdm.mastering_record rename column lei to match_value;
alter table mdm.mastering_record alter column match_value type varchar(128);
alter index mdm.mastering_record_lei rename to mastering_record_match_value;
```

On MySQL: `alter table mastering_record change lei match_value varchar(128), rename index mastering_record_lei to
mastering_record_match_value;`. The kept values stay right: the column was only ever read for the joined source's rows.

## Parts

- [x] Failing test first: `tests/storage_adapters/test_mastering.py::test_a_name_rule_finds_its_waiting_record_by_the_identifier_its_pair_comparison_names` failed on `origin/main` (the golden record held only the filer; the waiting record of the other namespace was never paired); it passes on PostgreSQL and MySQL (2026-12-11 17:36 ET)
- [x] `mastering_record.lei` is `match_value varchar(128)` on both engines; `merge._merge` fills it from `_name_matched_namespaces`; `store.name_pairs` reads it (2026-12-11 17:36 ET)
- [x] Store tests on both engines: `test_mastering.py` 46 (PostgreSQL) and 38 + 8 skipped (MySQL); the other mastering store tests 64 and 51 + 13 skipped; Merge Stage unit and architecture tests 104 (2026-12-11 17:36 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: no other reader of the old column (mirror, Gold, silver, docs); both engines' rename statements valid; MySQL index 512 bytes. Two name rules that join one source by different identifiers are refused (`_name_matched_namespaces`), since the Stage keeps one value a record: `tests/unit/test_merge_name_veto.py::test_two_name_rules_joining_one_source_by_different_identifiers_are_refused` failed first with "DID NOT RAISE"; GoF "leave it"; `test_mastering.py` again 46 and 38 + 8 skipped (2026-12-11 17:36 ET)
- [x] The shared local store's `mdm.mastering_record` renamed right after the merge (#2604): `match_value varchar(128)` and its index `mastering_record_match_value`, read back from the store; the hosted store takes the same statement, or a reset, before its next load (2026-12-11 18:15 ET)
- [x] Learning → skill: `skills/mdm-engineering/MASTER-FIELDS.md`, "Schema changes": `install` creates only what is missing, so the pull request names the owner's statement and the owner runs it on every existing store when it merges (2026-12-11 17:36 ET)
