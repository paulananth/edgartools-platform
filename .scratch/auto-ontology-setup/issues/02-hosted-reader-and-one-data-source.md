# AutoOntology reads the hosted data database through one reader

Status: open

The hosted instance holds MDM, RDM and Silver as schemas of one `data` database, but the source list named three databases
and AutoOntology's connections pointed at an instance that no longer exists.

- [x] The source list is one entry per database that names its stores (`infra/catalog-sources.json`), and `catalog-readers.py provision` grants each named store's listed tables (2026-12-18 15:15 ET; `test_one_source_reads_the_listed_tables_of_every_store_it_names` failed first with `KeyError: 'store'`, passes on PostgreSQL)
- [x] The hosted reader `discovery_reader` is provisioned on the hosted `data` database: 14 readable relations, 0 writable, TLS (2026-12-18 15:15 ET; the provisioning command's own read-back)
- [x] AutoOntology's connection is the hosted reader, its containers recreated, and its ingestion ingested the one connection (2026-12-18 15:15 ET; the catalog lists `data` with 14 tables)
- [ ] Remove the two invented qualification databases (`invented_units`, `invented_units_b`) from AutoOntology's catalog so the verifier's scope check passes (needs the operator's word: it deletes catalog state)
- [ ] `catalog-auto-verify.py` confirms tables, columns and embeddings for `data`
- [ ] Enable semantic compilation after the embeddings confirm; ask one answerable and one unsupported question and read the SQL
- [ ] OpenMetadata: read back what the hosted rules published (catalog publication readback)
- [ ] Learning → skill: `auto-ontology/SKILL.md` names the single-source entry and the `--with pyyaml` the verifier needs (this PR)
