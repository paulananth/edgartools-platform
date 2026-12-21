# OpenMetadata owns business meaning, two ways with AutoOntology

Status: open

OpenMetadata is the system of record for business meaning (operator, 2026-12-21: "rules and inventory cannot be the system of
record it must be open metadata can we not have the bidirectional connection"; split chosen: "Meaning in OM"). Business meaning is
table and column descriptions, the glossary, domains, owners and certification; stewards edit it in OpenMetadata. The repository's
rules keep how data is processed (source extracts, matching rules, store schemas), which runs as code, and publish schemas, lineage
and quality results to OpenMetadata.

AutoOntology has no OpenMetadata connector, and nothing reads OpenMetadata back today, so both directions are built.

## Parts

- [ ] Research: OpenMetadata's API for reading descriptions, glossary, domains, owners and certification, and for suggestions a steward accepts (its suggestion/task feature), at the deployed server's version; each claim cited
- [ ] OpenMetadata to AutoOntology: the feed reads business meaning from OpenMetadata in place of the inventory, through the auto-ontology skill's `catalog-feed-apply.py`
- [ ] AutoOntology to OpenMetadata: what AutoOntology learns (descriptions, joins, worked queries) is sent as suggestions; nothing becomes meaning until a steward accepts it
- [ ] `rules catalog publish` writes schemas, lineage and quality, and leaves meaning a steward set in OpenMetadata as it is
- [ ] Seed: the meaning the inventory holds today is published to OpenMetadata once, so nothing is lost before the switch
- [ ] Skills and rules say OpenMetadata owns meaning: auto-ontology, auto-ontology-product-query, data-catalog, openmetadata, data-platform OWNERSHIP and GOVERNED, mdm-engineering REFINING-RULES
- [ ] Prove both directions end to end on the local OpenMetadata and AutoOntology: a steward's edit reaches an answer, and a suggestion appears in OpenMetadata
- [ ] Learning → skill
