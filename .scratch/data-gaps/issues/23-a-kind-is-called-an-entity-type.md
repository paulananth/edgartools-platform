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
- [ ] The name map: each name that means an entity type, and each kept, reviewed before any file changes
- [ ] Skills and docs say entity type
- [ ] The code set, the view, the columns, the merge rule files and the code renamed in one change, stored source records keeping their word
- [ ] `claude/hundred-questions` merged first (it changes the same semantic views file)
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
  - [ ] Hosted: the owner renames these tables before any init with the new code, row counts equal before and after; the stored schema file checksums change with them
  - [x] `source_record`, `golden_record_identifier`, `golden_record_role`, `match_decision`, `record_name_key`, `merged_file`, `merged_file_source` and `change_number` (approved "Yes"); tests pass (2026-12-23 12:43 ET)
  - [x] `mastering_review` is `steward_review` (operator: "steward_review"); contract, PostgreSQL and MySQL tests pass (2026-12-23 12:53 ET)
  - [ ] "Kind" to "entity type" in columns, rule files and code: after the tables, its name list shown first ("After the tables")
  - [ ] The hosted store changed for the two renamed tables, with no load running, from the merged commit (the plain rename of a table does not work: the store refuses a table with no registered spec):
    - [ ] Register the new tables (`deploy-silver.sh`, deployer file) and deploy the new loader image in the same window
    - [ ] Mirror: remove the two old tables and add the two new ones (an `alter` with removals, not `--add-only`); read it back
    - [ ] Fill: `silver derive` for `stock_split` (rebuilds line items for every company); run `ncen-fund-security-silver` for `ncen_fund_security`
    - [ ] Row counts equal, old against new; then remove the old tables, their spec rows and their queued change rows
    - [ ] AutoOntology synced; the same on the shared local store
- [ ] Learning → skill
