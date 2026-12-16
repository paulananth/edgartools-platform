# The AutoOntology adapter

Type: task
Status: resolved
Blocked by: 05, 06

## What to build

A destination adapter that feeds AutoOntology v1.4.0 from the inventory and reads only Certified datasets: it writes the model file (native or Apache Ossie YAML) with each term, table, column and attribute definition, derives the read grants from the Certified datasets inside the exposure ceiling, revokes them when certification is withdrawn, and reports what stays imported.

Proven on a throwaway v1.4.0 stack: a first import carries descriptions; a later import with `replace` updates terms and attributes but not table and column descriptions; a description certified in AutoOntology is kept and reported in `summary.conflicts` with a 200 status.

## Done when

- The adapter plans with no request, publishes in a declared scope, reads back, and reports each conflict and gap.
- A table or column definition has a tested update path, or the gap is named.
- Withdrawing certification stops the reads and the report names the imported state that remains.
- The local AutoOntology stack runs on v1.4.0 with the renamed environment variables checked by the operator.

## Parts

- [x] Qualify an Apache Ossie YAML import the same way as the native file (2026-12-15 12:02 ET): on the throwaway v1.4.0 stack an invented model imported natively and as Ossie gave the same results (first import carries descriptions; replace updates terms and column attributes only; a certified term description is kept and reported in `summary.conflicts` with 200); no real data used
- [ ] ~~Find a tested update path for a table or column description~~ deferred to 14: the feed needs it; a replace import leaves table and column descriptions as they were
- [x] Grants derived from Certified datasets inside the exposure ceiling (2026-12-15 14:31 ET): `catalog-readers.py --certified`; contract tests for the Certified selection (4 pass)
- [ ] ~~Build the feed (the model file of the Certified tables' definitions)~~ deferred to 14: separate build on the same inventory, no part of the grants or withdrawal
- [x] Prove withdrawal: the reads stop and the report lists what remains (2026-12-15 14:31 ET): `tests/integration/test_autoontology_reader_withdrawal.py` on a disposable PostgreSQL (a withdrawn table is revoked, the others stay; the last withdrawal revokes all); the report names `revoked`, and the skill says the imports stay until a catalog reset
- [ ] ~~Start the operator's AutoOntology stack on v1.4.0 after the operator checks its `.env`~~ deferred to 14: waits for the operator's `.env` check; two invented test databases remain on the stack to reset first
- [x] Learning → skill (2026-12-15 15:49 ET): `skills/auto-ontology/SKILL.md` says `--certified` grants only the Certified tables, a withdrawn table is revoked, and what AutoOntology already imported stays until its catalog is reset
