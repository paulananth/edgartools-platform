# AutoOntology reads the hosted data database through one reader

Status: open

The hosted instance holds MDM, RDM and Silver as schemas of one `data` database, but the source list named three databases
and AutoOntology's connections pointed at an instance that no longer exists.

- [x] The source list is one entry per database that names its stores (`infra/catalog-sources.json`), and `catalog-readers.py provision` grants each named store's listed tables (2026-12-18 15:15 ET; `test_one_source_reads_the_listed_tables_of_every_store_it_names` failed first with `KeyError: 'store'`, passes on PostgreSQL)
- [x] The hosted reader `discovery_reader` is provisioned on the hosted `data` database: 14 readable relations, 0 writable, TLS (2026-12-18 15:15 ET; the provisioning command's own read-back)
- [x] AutoOntology's connection is the hosted reader, its containers recreated, and its ingestion ingested the one connection (2026-12-18 15:15 ET; the catalog lists `data` with 14 tables)
- [x] Remove the two invented qualification databases (`invented_units`, `invented_units_b`) from AutoOntology's catalog (2026-12-18 15:40 ET; operator said yes; ingestion service per-database delete, 202; the catalog lists `data` only)
- [x] `catalog-auto-verify.py` confirms tables, columns and embeddings for `data` (2026-12-18 15:40 ET; 14 of 14 tables, 147 of 147 columns, 161 embedded rows; but 11 of the 14 are the instance's own extension views, see the next parts)
- [x] The reader holds every table and view of the stores it names, read from the database at each provisioning (operator, 2026-12-18 15:44 ET: "all 126, no exceptions"; the exposure list, DQ checks and certification no longer narrow it; `test_the_reader_reads_every_table_and_view_of_its_stores_and_a_table_added_later_after_the_next_provisioning` failed on the old script)
- [x] Provision on the hosted store: the reader reads all 127 relations of `mdm`, `rdm` and `silver` (the operator's 126 was a miscount: silver has 101 tables and a view) (2026-12-18 15:51 ET; read-back: 0 writable, TLS)
- [x] AutoOntology ingests all of them: 127 of 127 tables, 1,353 of 1,353 columns, 1,607 embedded rows, the 60 s statement timeout no obstacle (2026-12-18 15:51 ET; `catalog-auto-verify.py`)
- [x] The instance's own extension views (11, readable by every login, in schemas the owner login does not own, so PUBLIC's USAGE could not be revoked) are reported by the verifier as outside the stores, not part of its check (2026-12-18 15:51 ET; operator: "do the verifier change and enable compilation")
- [x] Semantic compilation enabled (2026-12-18 15:51 ET; status running)
- [x] Compilation finishes with a success recorded (2026-12-18 16:52 ET; two runs, 1,293 of 1,353 columns and 0 of 127 tables described: 41 batches failed on a degraded model function, so a success is not a description count)
- [x] Compare re-running with feeding the inventory (2026-12-18 16:52 ET; re-run: no change; feed plan: 83 Certified silver tables, 83 table and 973 column definitions, none for mdm, rdm or the other 19 silver tables)
- [ ] Apply the feed on a throwaway stack first (the node `PATCH` route is read from the source, never run), then on the hosted catalog
- [ ] Ask one answerable and one unsupported question; read the SQL and rows
- [ ] OpenMetadata: read back what the hosted rules published (catalog publication readback)
- [x] Learning → skill: the Lessons section of `auto-ontology/SKILL.md`, the extension schemas in `aws-snowflake-operations`, and the connection-error rule in `CLAUDE.md` (2026-12-18 15:57 ET). Earlier: `auto-ontology/SKILL.md` names the single-source entry, the `--with pyyaml` the verifier needs and the all-relations scope (2026-12-18 15:44 ET; this PR). Its line that an insight claims every table read was Certified no longer holds for uncertified tables: reword when insights are qualified
