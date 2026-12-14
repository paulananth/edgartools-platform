# Pin the OpenMetadata and AutoOntology releases and recheck the research

Type: task
Status: resolved
Blocked by: none

## Question

The repository's pages cite OpenMetadata 2.0.2 and 2.0.7, and AutoOntology is pinned only to its main branch. Which release of each is the reference, and which claims in the research note must be re-verified on those releases (the test-result create schema, the webhook settings, AutoOntology's OpenAPI and upstream skills)?

## Parts

- [x] Find what each system is pinned to (2026-12-14 07:33 ET): OpenMetadata 2.0.7 in `infra/openmetadata/docker-compose.yml` (server and database) and on the running server; the OpenMetadata pages still cite 2.0.2 in nine places. AutoOntology had no pin in the repository: the local clone was an untagged commit from 2026-11-14 (project version 1.2.0), and upstream has releases v1.3.0 (2026-11-24) and v1.4.0 (2026-12-09).
- [x] The decision taken with the operator (2026-12-14 07:33 ET): one question, answered "A, pin 2.0.7 and v1.4.0, update autoontology".
- [x] Recheck the AutoOntology claims on v1.4.0 (2026-12-14 07:33 ET): ingestion is still direct database connections only; no rule, constraint or quality-result object; model import and export take native or Apache Ossie YAML; nine MCP tools, none writes; no file mentions OpenMetadata or ODCS. The research note's "no release tag" was wrong and is corrected.
- [x] Recheck the OpenMetadata claims on 2.0.7 (2026-12-14 07:33 ET): the result-create schema is `api/tests/createTestCaseResult.json`; the webhook settings are `entity/events/webhook.json` with an HMAC SHA256 signature in `X-OM-Signature` for a bearer `secretKey`; the data contract schema has `qualityExpectations`, `security`, `sla` and stores ODCS quality rules for round-trip import. The note cites `tests/testCaseResult.json` for the result model; that path returned 404 on the recheck, so the note now cites the create schema.
- [x] Update the local AutoOntology checkout to v1.4.0 (2026-12-14 07:33 ET): `git checkout v1.4.0` in the sibling clone (detached at `f6a21107b6da9522f470114262e692e54c0c796a`, project version 1.4.0, no local changes). Verified by `git describe --exact-match` and the project version.
- [x] The answer recorded under `## Answer` (2026-12-14 07:33 ET); the research note and the auto-ontology skill carry the pin.
- [ ] ~~Rebuild the AutoOntology images and start the stack on v1.4.0~~ deferred to the build: the containers are stopped and their images were built from the older commit; starting applies migrations to the existing volumes and calls an external model service, which needs the operator's approval and key.
- [ ] ~~Check the clone's private `.env` for the renamed variables~~ deferred to the operator: reading it was blocked. `PREVENT_SEMANTIC_FK_DB_QUERIES` is replaced by `SEMANTIC_FK_VALIDATION_ENABLED` with the meaning reversed, `ENABLE_TABLE_SQL_ATTRIBUTES` by `TABLE_SQL_ATTRIBUTES_ENABLED`, and Kumo predictions need `KUMO_PREDICTION_ENABLED=true`.
- [ ] ~~Recheck the nine 2.0.2 citations in the OpenMetadata skill on 2.0.7~~ deferred to a build ticket: each is a behaviour observed on a live server and needs its own read-back.
- [ ] ~~Import an ODCS contract into the local OpenMetadata, and find why its 68 quality rules show no result~~ deferred to the build: the import writes to the catalog, and the no-result cause needs a hosted run's receipts and the catalog configuration.
- [x] Learning → skill: `skills/auto-ontology/SKILL.md` names the reference release (v1.4.0), points its upstream links at that tag, and says to run the checkout at it.

## Answer

**The references are OpenMetadata 2.0.7 and AutoOntology v1.4.0.**

1. **OpenMetadata 2.0.7.** It is what the compose file and the running server use. Its pages' 2.0.2 citations are observations from before the upgrade; each needs a recheck on 2.0.7 before it is relied on.
2. **AutoOntology v1.4.0** (commit `f6a21107b6da9522f470114262e692e54c0c796a`, released 2026-12-09). Every claim the earlier tickets rest on holds on it. The local checkout is now at that tag.
3. **What the recheck added.** OpenMetadata's webhooks are signed (HMAC SHA256, `X-OM-Signature`, for a bearer destination), so a change feed from OpenMetadata is possible without a new mechanism. Its data contract has places for quality expectations, security and SLA. AutoOntology v1.4.0 adds answer checks inside its agent (inflated aggregates, empty results), which are not a rule object and are not exposed by any route or tool.
4. **Two upstream inconsistencies to know.** The v1.4.0 release notes say a BigQuery form exists in the UI and `docs/connections.md` says it does not; the notes mention a `conversation` request field that the OpenAPI file does not list.
5. **Not done here.** Rebuilding and starting AutoOntology on v1.4.0, and the renamed-variable check, are listed in the parts above.
