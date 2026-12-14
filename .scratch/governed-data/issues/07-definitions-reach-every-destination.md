# Business definitions reach every destination from the inventory

Type: grilling
Status: resolved
Blocked by: 02

## Question

AutoOntology builds its own term and column descriptions with a model unless it is given them. How do the business definitions written in the repository rules reach the semantic layer, and how is that made to work for any other catalog or semantic layer?

## Parts

- [x] The decision taken with the operator (2026-12-14 08:04 ET): one question with three options; answered "A, abstract this so it can be sent to other data catalogs and other semantic layers".
- [x] Write what each phase supplies toward a Governed Dataset (2026-12-14 08:04 ET): `skills/data-platform/GOVERNED.md`, with the owner, Certified and quality-results rows marked as not supplied today.
- [x] Write the destination adapter contract (2026-12-14 08:04 ET): `skills/data-catalog/references/PORTABILITY.md` covers a catalog, a semantic layer and a renderer, with an AutoOntology row.
- [x] Test that a model import into AutoOntology keeps a supplied description (2026-12-14 08:30 ET): on a throwaway v1.4.0 stack with invented data and no external model call (`replace` off and `embed` off for the first import), one table, one column, one term and one column attribute came back with their supplied descriptions; the same file again created nothing; torn down after (no container, volume or image left).
- [x] Test an update and a certified description (2026-12-14 08:30 ET): with `replace` on, a changed definition updated the term and the attribute but not the table or the column. A term description certified in AutoOntology was kept, and the import still returned 200 with the conflict in `summary.conflicts` and no rollback.
- [ ] ~~Find a tested way to update a table or column description after it is created~~ deferred to the build: the import writes them only once; the node-edit route was not tried.
- [x] Learning → skill: `data-platform/GOVERNED.md` (new), `data-platform/SKILL.md` (one link), `data-catalog/references/PORTABILITY.md` (the adapter contract and the AutoOntology row), `data-catalog/SKILL.md` (its description).

## Answer

**The inventory feeds every destination; a destination never authors a definition.**

1. **One writer.** Definitions are written once, in the repository rules. The inventory derived from them (ticket 02) is the only input to a destination.
2. **The semantic layer is fed from the inventory.** For AutoOntology the feed is a model file (native or Apache Ossie YAML) carrying terms, mappings, relationships and metrics. Its model-written descriptions stay proposals until the inventory's definition replaces them. AutoOntology does not read OpenMetadata, and OpenMetadata does not feed it.
3. **One adapter contract for any destination.** An adapter plans with no request, publishes in a declared scope and idempotently, reads back and names what it did not read, and lists the concepts the destination lacks. A new catalog or semantic layer is one adapter plus a mapping from a logical key to its native identity, declared as configuration. The rules and the other destinations do not change.
4. **Options not taken.** OpenMetadata feeding AutoOntology makes the semantic layer depend on the catalog and lets a catalog edit reach it without returning to the rules. OpenMetadata as the record for definitions reverses the one-way publish and puts every definition at risk in a catalog reset.
5. **Proved on v1.4.0.** A first import carries descriptions for tables, columns, terms and attributes. A repeat import is idempotent. With `replace` on, only term and attribute descriptions update. A description certified in AutoOntology is kept and reported in `summary.conflicts` with a 200 status, so the adapter reads the summary, never the status.
6. **Open.** A table or column definition has no tested update path, and a person can certify a description in AutoOntology. The rule is that definitions change only in the rules, and the adapter reports any conflict to the steward.
