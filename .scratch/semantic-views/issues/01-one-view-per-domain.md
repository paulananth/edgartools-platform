# 01. One semantic view per business domain, in AutoOntology

Status: resolved

The operator, 2026-12-20: "yes, certify company_measure and draft the semantic view, need separate semantic view based on domain, mdm and
rdm may repeat, not a monolithic, create skill for building semantic view"; "semantic views are sitting in auto ontology in the skill";
"data profile should feed the creation of semantic view pk and joins"; "add this to skill"; "yes, write to auto ontology and keep the mirror
running, fix the skills" (spelling corrected).

- [x] `company_measure` is Certified, with the five other tables of its source (2026-12-20 13:57 ET): the operator's earlier yes to certifying the
      financial tables covers those. The gate read only tables a target lands, not those it derives; it reads both.
      `test_a_table_a_target_derives_has_its_lineage_and_one_it_only_reads_has_none` failed first on `main`'s `certified.py`:
      `assert (1 == 0)`, "visit_row has no lineage: no target of this source lands it".
- [x] Why AutoOntology held no primary key (2026-12-20 13:57 ET): its PostgreSQL reader asks a catalog view that hides keys from a login that only
      selects. Measured as that login: 0 seen, 125 declared (14 MDM, 10 RDM, 101 silver).
- [x] Every declared join is measured on the store AutoOntology reads (2026-12-20 13:57 ET): 50 of 51 declared parents have a key of two columns, whose
      `row` is the child's own line. Both columns together find almost nothing (6 of 3,371 rows for `ncen_filing`); the parent's id alone is
      unique and found by at least 99.8% of each child's rows. `relationship_path` is refused: it holds no row.
- [x] The seven views are declared: a worked query and 21 metrics, every statement run as the catalog reader (2026-12-20 13:57 ET)
- [x] The write was tried on a restored copy of AutoOntology's database (2026-12-20 13:57 ET): 125 keys and 41 links added, the counts of terms,
      attributes and columns unchanged, a second run writes nothing; the copy was dropped
- [x] Written live after a backup, read back by `semantic_views.py` (2026-12-20 13:57 ET): 125 keys, 51 joins, 7 zones, 7 worked queries, 21 metrics, 0 missing
- [x] A question in each domain against the same figure from the store (2026-12-20 13:57 ET): six equal (companies with a 2025 net
      margin 3,241; managers reporting a quarter 8,838; funds with a custodian in the latest period 2,180; fund series over 1 billion 1,742;
      private funds 36,661; companies filing to go public 4,529). Insider purchases differ by one row of 5,000 shares in 111.5 million, which
      its filer coded both a purchase and a disposal: AutoOntology leaves it out
- [x] Review (2026-12-20 13:57 ET): `risky-reviewer` on three axes. GoF: leave it. Standards
      and Spec, nothing blocks: fixed are the missing period filter in the registered-funds query, funds one adviser reports twice in a
      month (6,671, counted twice in the private-funds query), the copied count and the masked-column check in the tests, and a partial
      backup left by a timeout. Left: a metric is matched by its name, which AutoOntology keeps unique across its model
- [x] Learning → skill (2026-12-20 13:57 ET): `skills/semantic-views/SKILL.md` (how AutoOntology holds domains, the profile feeds keys and joins, declare, put in and
      check); `skills/auto-ontology/SKILL.md` (a sync clears the keys, so `apply` follows it)
