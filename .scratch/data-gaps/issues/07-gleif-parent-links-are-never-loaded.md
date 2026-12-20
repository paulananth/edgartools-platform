# No parent company link from GLEIF is loaded

Type: task
Status: open
Kind: loader issue
Blocked by: 02

Loader issue: configuration. Read on the hosted store as the catalog reader, 2026-12-20.

The rules declare `IS_DIRECTLY_CONSOLIDATED_BY` and `IS_ULTIMATELY_CONSOLIDATED_BY`; the store holds no link of either type among 425,405. The GLEIF source reads the relationship file in its rules (`gleif.relationships.v1`), but no load job takes the `golden-copy` input that holds it, and the daily capture fetches only the Level 1 file. That capture's files are links to a folder that is gone, and the bucket never had it.
The empty `relationship_path` table and the never-filled `source_relationship_status` and `source_registration_status` columns follow from it.

**Question asked:** The audit's `input no load takes`; then which relationship types have rows, computed on the store, as no row exists to ask about.

## Checklist

- [ ] A load job for the relationship file, and for the reporting exceptions
- [ ] The daily GLEIF capture fetches the relationship and exception files beside Level 1 (the operator's word on the provider requests)
- [ ] The unusable `golden-copy` input is replaced by a whole capture
- [ ] Both link types are in the store, counted against the file's own records; `relationship_path` holds the ultimate parents
- [ ] Asked of AutoOntology: how many companies have an ultimate parent
- [ ] Learning → skill
