# AutoOntology reads the hosted data database through one reader

Status: open

The hosted instance holds MDM, RDM and Silver as schemas of one `data` database, but the source list named three databases
and AutoOntology's connections pointed at an instance that no longer exists.

- [x] The source list is one entry per database that names its stores (`infra/catalog-sources.json`), and `catalog-readers.py provision` grants each named store's listed tables (2026-12-18 15:15 ET; `test_one_source_reads_the_listed_tables_of_every_store_it_names` failed first with `KeyError: 'store'`, passes on PostgreSQL)
- [x] The hosted reader `discovery_reader` is provisioned on the hosted `data` database: 14 readable relations, 0 writable, TLS (2026-12-18 15:15 ET; the provisioning command's own read-back)
- [x] AutoOntology's connection is the hosted reader, its containers recreated, and its ingestion ingested the one connection (2026-12-18 15:15 ET; the catalog lists `data` with 14 tables)
- [x] Remove the two invented qualification databases (`invented_units`, `invented_units_b`) from AutoOntology's catalog (2026-12-18 15:40 ET; operator said yes; ingestion service per-database delete, 202; the catalog lists `data` only)
- [x] `catalog-auto-verify.py` confirms tables, columns and embeddings for `data` (2026-12-18 15:40 ET; 14 of 14 tables, 147 of 147 columns, 161 embedded rows; but 11 of the 14 are the instance's own extension views, see the next parts)
- [x] The reader holds every table of the exposure list, with or without a DQ check (2026-12-18 15:40 ET; operator: "it is not dependent on dq checks remove the condition"; `test_the_reader_is_granted_every_listed_table_with_or_without_a_dq_check` failed first with `['tested_visit'] != ['bare_visit', 'tested_visit']`)
- [ ] Provision again on the hosted store: the reader then reads the 8 listed tables (5 silver, 2 mdm, 1 rdm)
- [ ] Keep the instance's own extension views (`lake_iceberg`, `lake_table`, `snowflake_cdc`, `pg_stat_statements`: readable by every login) out of AutoOntology: the verifier fails on any imported table outside the exposure list, and the 11 already imported are removed
- [ ] Gold: Snowflake Gold views and tables visible to AutoOntology (operator, "all gold views and tables must be visible to auto ontology"): decide the connection (Gold reader identity) and the exposure list's Gold entries
- [ ] Enable semantic compilation after the embeddings confirm; ask one answerable and one unsupported question and read the SQL
- [ ] OpenMetadata: read back what the hosted rules published (catalog publication readback)
- [ ] Learning → skill: `auto-ontology/SKILL.md` names the single-source entry and the `--with pyyaml` the verifier needs (this PR)
