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
- [ ] The hosted store holds `entity-types` and no `mdm-kinds`: publish, retire, views, Gold, mirror, AutoOntology. `reload_rdm.py`, `rdm retire mdm-kinds 1`, `rdm reference`, mirror refresh, Gold build, drop the old Gold view by hand (nothing drops it), AutoOntology sync, feed and views. Retiring keeps the empty `code_set` row; only "Rebuild RDM alone" removes it
- [x] Skill rule "never a nonsense or a common name" in data-modeling NAMING.md, read back in the file; contract and architecture tests pass (2026-12-23 10:32 ET)
- [ ] **Names that are nonsense or say nothing** (139 tables and views checked on the hosted store, 2026-12-23; operator: "Note every one of the changes and start"):
  - [x] `company_split` is `stock_split`; split build tests pass on two stores (6 each), contract and architecture tests pass (2026-12-23 11:18 ET)
  - [x] `ncen_fund_security_item` is `ncen_fund_security`; contract and architecture tests pass (2026-12-23 11:18 ET)
  - [ ] `set_aside` to `held_back_identifier` (130 files; "set aside" also names the classification outcome, which keeps its words)
  - [ ] `mdm.mastering_master` to `golden_record`, `mastering_deferred` to `deferred_record`, `mastering_withheld` to `withheld_identifier` (engine code and schema)
  - [ ] `mdm.migration` to `applied_schema_file`
  - [ ] `rdm.level` to `code_hierarchy_level`
  - [ ] `report_filing`: a name to be approved, since it holds periodic, current and ownership reports ("periodic report filing" would not fit the ownership ones)
  - [ ] `fund_adviser_listed_17b` and `fund_adviser_listed_18b`: the form's wording for items A.17(b) and A.18(b) of Schedule D 7.B(1), then a name each, approved
  - [ ] Operator's call, not a change yet: the `ncen_`, `nport_` and `adv_` form-code prefixes; the platform tables `build_checkpoint`, `changed_partition`, `table_context`, `table_spec` in `silver`
  - [ ] The hosted store renamed once by its owner for each renamed table, with its spec registration, the mirror (out and back), Gold and AutoOntology, row counts equal before and after
- [ ] Learning → skill
