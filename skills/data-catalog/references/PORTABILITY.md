# Replace the catalog, the semantic layer or the renderer without redefining the data

Keep business meaning and logical identities in the owning configuration. Use
the existing definitions to produce a reviewable destination-neutral inventory
and typed relationships; do not build another metadata database as a prerequisite.
The catalog, the semantic layer and independent visualization consume the same meaning. Neither
one is the sole place where a glossary definition or lineage transformation lives.

Preserve these in a portable inventory/export:

- logical key, object type, display name, definition, configuration provenance;
- subject-domain membership and independent processing-layer classification;
- technical containment, field identity/grain and glossary associations;
- pipeline/stage dependency, input/output mapping and transformation meaning;
- separate labeled control interactions, matching rules and quality definitions;
- actual responsibility, review/proposal state and qualified execution-evidence
  references where present, without fabricated approvals or results.

Record native destination identity as a mapping from the logical key, alongside
destination type/version and ownership scope. A renamed native FQN or a new
vendor must not silently create a different logical subject. One shared step
keeps one logical identity even when several pipelines reference it.

If a target lacks a native concept, identify the precise gap and propose an
explicit representation or companion view. A description-only fallback is
not equivalent to a searchable native association or traversable lineage edge.
Do not silently flatten typed links, lose field detail or infer relationships
from similar display names.

## The inventory

`bezalel rules inventory` prints it: each dataset (a source) with its owner and Certified entry, its exposure, and for
each silver table the description, domains, fields with their sensitivity labels, the targets that land it, and its quality
rules, each with the case name a result is posted under; and the `masters`, each mastered entity type with its identifiers and
limits, the datasets that fill it and its exposure. It is made from the rules files alone, so a new source enters by
adding its files, and its version is the rules digest. No file holds it and no destination edits it; the catalog plan reads
it for owners and Certified tables. `rules inventory --odcs <source> <table>` writes one table as an Open Data Contract
Standard contract, checked against the official schema; ODCS is a view, since it has no place for a certification,
lineage, a quality result or the exposure ceiling.

## What a destination adapter does

One contract serves every destination entity type: a catalog (assets, glossary, lineage, quality definitions and results), a
semantic layer (terms, mappings, relationships and metrics; it reads only Certified datasets) and a renderer. The
adapter reads only the inventory, never another destination, and does four things:

- **plan:** reads the inventory and the destination's mapping, makes no request, and lists what it would write and what
  the destination cannot hold;
- **publish:** writes in a declared scope, idempotently, and owns only the objects it creates;
- **readback:** compares the logical inventory with the native objects and says what it did not read;
- **gaps:** names each concept the destination lacks, with the representation chosen for it.

A new destination is one adapter and one mapping from a logical key to its native identity, declared as configuration.
The rules and the other destinations do not change.
Read a destination's answer for what its body reports, never the status alone: a publish can succeed and still keep
the destination's own value over the inventory's.

A definition is written once, in the rules. A destination never authors one. A semantic layer whose own model writes
descriptions keeps those as proposals; the inventory's definition replaces them, and a destination that cannot take a
supplied description is a gap to name before it is used. Qualify each adapter on one invented example through plan,
publish and readback before it is relied on.

## Destination differences to verify

| Destination | Documented distinction | Qualification boundary |
|---|---|---|
| OpenMetadata | Domains and vocabulary coexist with service-based technical containment; asset lineage edges can reference a pipeline. | Use the pinned adapter reference and actual API readback. Native control-lane presentation remains a separate question. |
| Alation | A DataFlow is a process connecting source and target objects. Unresolved lineage object keys may produce temporary objects. | Resolve object identities first and test against the selected instance's API/version. Do not claim a pipeline-task or domain mapping just because similarly named objects exist. |
| Collibra | Community contains typed domains; an asset belongs to one domain and has an asset type. Terms and technical objects connect through configured relation types. Business and technical lineage are different representations. | Map a logical subject to the approved operating model. A subject-domain membership may require relationships across native containers; do not duplicate physical assets to force a one-to-one mapping. |
| AutoOntology (semantic layer) | Reads databases; its only import is a model file (native or Apache Ossie YAML) of terms, mappings, relationships and metrics. A first import writes table, column, term and column-attribute descriptions. A later import with replace on updates term and attribute descriptions only; table and column descriptions are written once, when the row is created. A description a person certified in AutoOntology is kept, and the import still returns success with the conflict listed in its summary. Its own model writes descriptions unless it is given them. It has no quality object. | Use the pinned release. Read the import's `summary.conflicts` every time, never the status alone. A table or column definition has no tested update path: name it as a gap. Read only Certified datasets. |
| Independent renderer | Layout, expansion and control lanes are presentation capabilities. | Read the same logical inventory and preserve its typed links. Test overview → pipeline → stage → fields independently from native catalog readback. |

Alation and Collibra are researched mappings, not installed or live-tested
adapters. Do not provision them or claim compatibility without an approved
destination and a connected invented proof. Licensing and connector availability
are instance-specific; verify them before promising native lineage behavior.

## Qualification for another destination

Apply [connected qualification](../SKILL.md#qualify-one-connected-example-first)
to the selected destination. Normalize only its documented representations
when comparing the logical model with native readback. For a separate renderer,
compare the underlying objects and typed links, not pixels.

Keep the old destination until the selected replacement's review and native
qualification pass. Export/import test evidence is distinct from live adapter
qualification. Catalog portability does not authorize a data migration or a
change to execution bookkeeping.

## Primary references

- [Alation lineage and DataFlows](https://developer.alation.com/dev/reference/lineage-overview)
- [Alation API overview](https://developer.alation.com/dev/docs/alation-api-overview)
- [Collibra operating model](https://productresources.collibra.com/docs/collibra/latest/Content/to_operating-model.htm)
- [Collibra business glossary](https://productresources.collibra.com/docs/collibra/latest/Content/BusinessGlossary/to_business-glossary.htm)
- [Collibra lineage distinctions](https://productresources.collibra.com/docs/collibra/latest/Content/CollibraDataLineage/co_collibra-data-lineage.htm)
