# A Kind is called an Entity Type

Type: task
Status: open
Kind: naming
Blocked by: none

The operator, 2026-12-23: "Can we call it entity instead of kind", option 2 (words and names), then "Agreed" to: rename everything to
entity type except the word inside stored source records, whose record id is computed from that text; SEC's own field `entity_type`
keeps its name. No id changes and nothing is reloaded.

Other meanings of "kind" stay: of an identifier, a relationship, a report, a worker, a Bronze Artifact, an industry.

## Checklist

- [x] The glossary says Entity Type (`CONTEXT.md`) (2026-12-23 08:02 ET)
- [ ] The name map: each name that means an entity type, and each kept, reviewed before any file changes
- [ ] Skills and docs say entity type
- [ ] The code set, the view, the columns, the merge rule files and the code renamed in one change, stored source records keeping their word
- [ ] `claude/hundred-questions` merged first (it changes the same semantic views file)
- [ ] The hosted store's columns renamed once by its owner, after a backup, with no load running and no open run; row counts per entity type equal before and after
- [ ] AutoOntology synced, the semantic views applied, and the three questions on the renamed list asked
- [ ] Learning → skill
