# 01. One semantic view per business domain, drafted from the rules

Status: resolved

The operator, 2026-12-20: "yes, certify company_measure and draft the semantic view, need separate semantic view based on domain, mdm and
rdm may repeat, not a monolithic, create skill for building semantic view" (spelling corrected).

- [x] `company_measure` is Certified, with the five other tables of its source (2026-12-20 13:21 ET): the operator's earlier yes to
      certifying the financial tables covers those. The gate read only tables a target lands, not those
      it derives; it reads both. `test_a_table_a_target_derives_has_its_lineage_and_one_it_only_reads_has_none` failed first on `main`'s
      `certified.py`: `assert (1 == 0)`, "visit_row has no lineage: no target of this source lands it".
- [x] ADR 0017, `CONTEXT.md` and the modeling guides say one view per domain, masters and code sets repeated, no join between facts (2026-12-20 13:21 ET)
- [x] `bezalel/gold/semantic.py` drafts every declared domain (2026-12-20 13:21 ET): seven drafts, each valid against the Ossie 0.1.1 schema (one-off run of
      jsonschema on the published file), every column found in its rendered Gold view (`tests/contracts/test_semantic_views.py`, 13 pass)
- [x] The code joins were counted on the local store, up to 200,000 filled rows each (2026-12-20 13:21 ET): line items, currencies and transaction codes match
      in full, N-CEN country but one row. Private-fund country matched none of 157,212 and the prospectus exchange none of 1: not declared.
- [x] Whether AutoOntology can supply the views (2026-12-20 13:21 ET): no. Its Ossie export answers 422 (a column in two terms), is over Silver, holds no
      metric, and its converter writes 0.3.0.dev0 where the warehouse takes 0.1.1.
- [x] Every metric computes over a number, and its instructions say what the specs say (2026-12-20 13:21 ET): the Spec review found N-PORT value called US dollars
      (it is in the row's currency), derivative lines added to shares, notices counted as reports and any stage counted as filed; each is
      corrected, the last three inside the metric. A median over a fee kept as text is refused by the generator and replaced.
- [x] Review (2026-12-20 13:21 ET): `risky-reviewer` on three axes. Standards and GoF: nothing blocks. Spec: one blocking, corrected with the part above.
- [x] Learning → skill (2026-12-20 13:21 ET): `skills/semantic-views/SKILL.md` rewritten around the generator; `skills/auto-ontology/SKILL.md` names the export's refusal
