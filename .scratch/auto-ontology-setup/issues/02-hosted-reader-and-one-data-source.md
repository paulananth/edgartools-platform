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
- [ ] Provision on the hosted store: the reader reads all 126 relations of `mdm`, `rdm` and `silver`
- [ ] AutoOntology ingests all of them: tables, columns and embeddings confirmed by the verifier; its 60 s statement timeout checked against the largest tables
- [ ] Keep the instance's own extension views (`lake_iceberg`, `lake_table`, `snowflake_cdc`, `pg_stat_statements`: readable by every login) out of AutoOntology: the verifier fails on any imported table outside the exposure list, and the 11 already imported are removed
- [x] Gold: the operator chose the Postgres tables that are Gold's source over a Snowflake connection (2026-12-18 15:44 ET: "or expose all the tables in postgress that is the source to gold layer")
- [ ] Enable semantic compilation after the embeddings confirm; ask one answerable and one unsupported question and read the SQL
- [ ] OpenMetadata: read back what the hosted rules published (catalog publication readback)
- [x] Learning → skill: `auto-ontology/SKILL.md` names the single-source entry, the `--with pyyaml` the verifier needs and the all-relations scope (2026-12-18 15:44 ET; this PR). Its line that an insight claims every table read was Certified no longer holds for uncertified tables: reword when insights are qualified
