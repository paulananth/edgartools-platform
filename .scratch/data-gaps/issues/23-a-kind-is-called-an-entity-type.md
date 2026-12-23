# A Kind is called an Entity Type

Type: task
Status: open
Kind: naming
Blocked by: none

The operator, 2026-12-23: "Can we call it entity instead of kind", option 2 (words and names), then "Agreed" to: rename everything to
entity type except the word inside stored source records, whose record id is computed from that text; SEC's own field `entity_type`
keeps its name. No id changes and nothing is reloaded.

Other meanings of "kind" stay: of an identifier, a relationship, a report, a worker, a Bronze Artifact, an industry.

## Checklist

- [x] The glossary says Entity Type (`CONTEXT.md`) (2026-12-23 08:02 ET)
- [x] [The name map](../entity-type-name-map.md) reviewed before any file changes (operator, on the list with rule-file keys kept as "kind": "Yes for now") (2026-12-23 16:24 ET)
- [x] Skills and docs say entity type where the word means one; every changed line read, contract and architecture tests pass (2026-12-23 16:24 ET)
- [ ] ~~The same in `skills/data-governance/SKILL.md` and `skills/data-platform/OWNERSHIP.md`, one line each~~ deferred to this ticket's next change: a Codex worktree was editing both
- [ ] ~~Comments in scripts and engine modules the name map did not list, and test names~~ deferred: they change no behaviour and no reader of the data sees them
- [x] The code set, the view, the columns, the merge rule files and the code renamed, stored source records keeping their word; record ids unchanged (`test_record_ids_are_stable.py`); the digests of the merge policy and every source compared equal before and after; contract, PostgreSQL and MySQL storage, integration, installed-bundle and Rust tests pass (2026-12-23 16:24 ET)
- [x] `claude/hundred-questions` merged first (#2992) (2026-12-23 16:24 ET)
- [ ] The hosted store's columns renamed once by its owner, after a backup, with no load running and no open run; row counts per entity type equal before and after
- [ ] AutoOntology synced, the semantic views applied, and the three questions on the renamed list asked
- [x] The code list `mdm-kinds` is `entity-types` and its view `ref_entity_types` (operator's choice, "ref_entity_types (Recommended)"); contract and architecture tests pass (2026-12-23 10:32 ET)
- [x] The hosted store holds `entity-types` and no `mdm-kinds`: RDM rebuilt from git ("Yes for both", 2026-12-23 10:39 ET); 14 versions, 7,866 codes, both readers read 14 views, mirror 101 tables replicating, `REF_ENTITY_TYPES` 7 rows, `REF_MDM_KINDS` dropped, AutoOntology verify passed (2026-12-23 11:36 ET)
- [x] Skill rule "never a nonsense or a common name" in data-modeling NAMING.md, read back in the file; contract and architecture tests pass (2026-12-23 10:32 ET)
- [ ] **Names that are nonsense or say nothing** (139 tables and views checked on the hosted store, 2026-12-23; operator: "Note every one of the changes and start"):
  - [x] `company_split` is `stock_split`; split build tests pass on two stores (6 each), contract and architecture tests pass (2026-12-23 11:18 ET)
  - [x] `ncen_fund_security_item` is `ncen_fund_security`; contract and architecture tests pass (2026-12-23 11:18 ET)
  - [x] The table `set_aside` is `held_back_identifier` (the rule action and count word `set_aside` stay); contract, architecture, table and links tests pass (2026-12-23 12:00 ET)
  - [x] `mdm.mastering_master` to `golden_record`, `mastering_deferred` to `deferred_record`, `mastering_withheld` to `withheld_identifier` (engine code and schema): done, as the line below says (2026-12-23 12:43 ET)
  - [x] `mdm.migration` to `applied_schema_file`: done, as the line below says (2026-12-23 12:43 ET)
  - [x] `rdm.level` to `code_hierarchy_level`: done, as the line below says (2026-12-23 12:43 ET)
  - [x] `report_filing` is `company_filing` (operator: "Change the name to report_filing to company_filing"); contract and architecture tests pass (2026-12-23 11:56 ET)
  - [x] `fund_adviser_listed_17b` is `private_fund_primary_adviser` and `18b` is `private_fund_other_adviser` ("Main and other"; the form's wording not checked against the SEC); contract and architecture tests pass (2026-12-23 11:56 ET)
  - [x] The `ncen_`, `nport_` and `adv_` prefixes stay ("Keep them"); `table_spec` and `table_context` keep their names and move (ticket 26) (2026-12-23 11:56 ET)
  - [x] `rdm.level`, `mastering_master`, `mastering_deferred`, `mastering_withheld` and `mdm.migration` are `code_hierarchy_level`, `golden_record`, `deferred_record`, `withheld_identifier` and `applied_schema_file`; PostgreSQL and MySQL storage tests pass (2026-12-23 12:37 ET)
  - [x] MDM init drops no table, since no prefix marks a mastering table (2026-12-23 12:43 ET)
  - [x] `source_record`, `golden_record_identifier`, `golden_record_role`, `match_decision`, `record_name_key`, `merged_file`, `merged_file_source` and `change_number` (approved "Yes"); tests pass (2026-12-23 12:43 ET)
  - [x] `mastering_review` is `steward_review` (operator: "steward_review"); contract, PostgreSQL and MySQL tests pass (2026-12-23 12:53 ET)
  - [ ] "Kind" to "entity type" in columns, rule files and code: after the tables, its name list shown first ("After the tables")
  - [ ] The hosted store changed from the merged commit, in one window ("The hosted cutover" below)
  - [x] Review (Standards, Spec, GoF, `risky-reviewer`): GoF leave it; Standards and Spec findings fixed or listed in the cutover (2026-12-23 13:00 ET)
- [x] Table names audited again after the renames, from the schema files and silver specs (2026-12-23 13:00 ET)
- [x] `rules.mastering_policy`, `rules.rule_draft`, `rules.dataset_contract_version`, `bookkeeping.run_progress`,
  `bookkeeping.resource_lease`, `journal.journal_event`, `ncen_fund_master_fund`, `ncen_fund_feeder_fund` and
  `adv_custodian` (approved "Agreed"); contract tests and storage tests on PostgreSQL and MySQL pass (2026-12-23 13:12 ET)
- [x] The seven renamed tables keep their load targets' names, by which a loaded file is recognised, so no file is
  read again (contract tests, 2026-12-23 13:18 ET)
- [x] Review (Standards, Spec, GoF, `risky-reviewer`): GoF leave it; Standards and Spec findings fixed (the data-sharing manifest's two columns, cutover steps, words replaced where they meant something else) (2026-12-23 16:48 ET)
- [ ] `fund_adviser_role` keeps its name: no better one is proposed
- [ ] Learning → skill

## The hosted cutover

One window, no load running, the new image deployed only at step 6. Rows stay where they are: every table is renamed
in place by the owner, so nothing is loaded again. Loading a renamed `company_filing` instead would leave it empty,
since the Change Journal already holds its files. The mirror list changes under the standing rule (operator,
2026-10-17: "auto merge and not ask for approval"): the same rows under new names.

- [ ] 1. Count rows of every table to be renamed or moved, or with a renamed column; back up; mirror: remove the old
  names, and `master_binding` and the other tables whose columns change
- [ ] 2. As owner, silver: create `config` and `silver_change_journal`; move `table_spec`, drop `silver.table_context`;
  rename `company_split`, `set_aside`, `report_filing`, `ncen_fund_security_item`, `fund_adviser_listed_17b` and `18b`
  in place, with their indexes and constraints, their `table_spec` row (`table_name` and `spec->>'table'` together)
  and queued change rows; move `changed_partition` to `silver_change_journal.pending_recalculation` the same way
- [ ] 3. As owner, MDM: rename the tables, their indexes and constraints, and the sequence `mastering_number` to
  `change_number` (a new one would start below the stored change numbers); then the stamp table to
  `applied_schema_file`, its checksum last
- [ ] 3a. As owner, rename the columns: `golden_record.kind` and `kind_version` to `entity_type` and
  `entity_type_version` (init only creates a table that is absent and would not notice, so read the column names back);
  `master_binding.kind` to `entity_type`, with its `table_spec` row's column name and `partition`; and
  `held_back_identifier.probable_kind` to `probable_entity_type`, with its `table_spec` row's column name
- [ ] 4. As owner, RDM: rename `level` to `code_hierarchy_level` with its constraints and trigger and the checksum on
  schema `rdm`, or rebuild RDM from git again
- [ ] 4a. With no run open, as owner, `control` and `config`: rename the Bookkeeping and Rules tables with their
  indexes and constraints, and the Change Journal's table keeping its index and constraint names. Replace every
  Bookkeeping function that names a renamed table (`authority`, `claim_unit`, `finish`, `finish_expand`,
  `finish_resource`, `release_unit`, `renew_unit`, `start_run`). Record the new checksum of each changed SQL file,
  both of the Change Journal's. Read each table's row count before and after its store's init
- [ ] 4b. As owner, silver: `adv_custody`, `ncen_fund_master` and `ncen_fund_feeder` in place, as in step 2
- [ ] 5. Provision (`provision_hosted_store.py --confirm`), then init of each store: each reports nothing to install
- [ ] 6. Deploy the image; register every silver spec that changed
- [ ] 7. Mirror: add back every table removed in step 1, under its new name where renamed (`master_binding` keeps its
  name), read back, set `verified: true`
- [ ] 8. Build Gold and drop the old views; row counts equal old against new
- [ ] 9. AutoOntology synced, views applied; the shared local store the same

