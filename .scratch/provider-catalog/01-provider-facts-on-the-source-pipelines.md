# Ticket 01: a source's provider facts on its pipelines in the catalog

Status: open (the live publish and readback remain)

Operator, 2026-12-01: asked whether the provider registry belongs in OpenMetadata and whether it is tied to the
pipeline visualized there; then "Yes and implement". Decision: the settled facts of each source (provider,
authoritative page, cadence, access rules, what it publishes, how to learn what changed, our capture) are shown on the
source's pipeline service and its target pipelines. The unverified list and the research method stay in
`skills/data-operations/PROVIDERS.md`; the registry row is the one place to edit.

## Parts

- [x] Provider file `sources/providers.yaml`, outside every source folder so no source's processing identity changes and no file is processed again (2026-12-01 18:07 ET; GLEIF and the three SEC submissions sources, a block of text each).
- [x] The catalog plan reads it and adds a provider paragraph to the source's pipeline service and target pipelines; a step pipeline gets none (2026-12-01 18:07 ET; `tests/unit/test_rules_catalog.py` provider tests: 6 passed).
- [x] An entry naming no declared source, or missing its provider, authority, cadence or access, is refused (2026-12-01 18:07 ET; two tests).
- [x] A test fails when an entry has no registry row or names a page the registry does not (2026-12-01 18:07 ET).
- [x] The other sources' entries: all 20 declared sources carry one, copied from settled registry rows, and a test fails when a source has none (2026-12-01 18:39 ET; test_rules_catalog provider tests).
- [ ] Live publish to OpenMetadata and readback of one service and one pipeline description (the publisher compares the pipeline projections already; not run here).
- [ ] Reference sets and captured folders (the registry's reference rows) on their dataset entities, if the operator wants them there.
- [x] Learning → skill: `skills/data-catalog/SKILL.md` ("What a provider says about a source") and `skills/data-operations/PROVIDERS.md` carry the rule (2026-12-01 18:09 ET; skill lints 183 passed).
