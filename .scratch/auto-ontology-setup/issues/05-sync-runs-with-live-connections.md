# 05. The AutoOntology sync runs end to end and its containers hold the source connections

Status: resolved

The operator asked to "resync open metadata and auto ontology", then "fix skills" (2026-12-19). The sync as the skill
wrote it could not run, and the running containers had no source connection while the verifier passed:

- the skill named an owner login file that does not exist; the hosted owner login is `owner.env` in the private
  configuration folder's `hosted/`;
- `sync-auto` ran the reader provisioning without the repository or `sqlalchemy`, which it imports to build the owner's
  URL (`ModuleNotFoundError`);
- `catalog-services.sh` passed the upstream Compose file alone, so a start or a recreate left out the checkout's local
  override (ports on localhost, the backend on 3101);
- that override set `CONNECTION_STRINGS` to empty in both model containers, and the verifier compared the `.env` file,
  not what the containers run.

- [x] `sync-auto` defaults the owner login to `$CONFIG_HOME/hosted/owner.env`, refuses a missing one, and runs the reader provisioning with the repository and `sqlalchemy`; the live sync provisioned the reader and recreated the three containers healthy (2026-12-19 09:34 ET)
- [x] `start`, `stop` and `sync-auto` load the checkout's override beside the upstream file; the recreated containers' Compose label lists both files and the backend is on 127.0.0.1:3101 (2026-12-19 09:34 ET)
- [x] The local override (outside the repository, its earlier copy kept beside it) sets ports only (2026-12-19 09:34 ET)
- [x] The verifier reads `CONNECTION_STRINGS` from the two running containers and names any without the approved readers. Failed first: `test_a_container_running_without_the_approved_connections_is_named` and `test_containers_running_the_approved_connections_name_none` (`AttributeError: ... no attribute 'unconnected'`); on the live stack before the sync it named both containers, where the file check had passed (2026-12-19 09:34 ET)
- [x] Live after the sync: the verifier confirms 127 tables and 1,353 columns by name, 1,480 objects embedded, none outside the stores that is not an extension's own; semantic compilation running with a success recorded earlier (2026-12-19 09:34 ET)
- [x] Both model roles still answer through the gateway in both containers (`gateway.py check --container`, PASS each) (2026-12-19 09:34 ET)
- [x] OpenMetadata resynced: `rules catalog publish` wrote 150 tables, 321 pipelines in 24 services and 28 terms, removed nothing; readback has 1 difference, a Certified dataset rule with no result, which only a load's verified quality receipts supply (2026-12-19 09:34 ET)
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (connections and credentials) (2026-12-19 09:34 ET)
- [x] Learning → skill: auto-ontology SKILL.md, sync section: containers are recreated only through `catalog-services.sh`, the override sets ports only, and the verifier reads the running containers (2026-12-19 09:34 ET)
- [x] Tessl advisory: a container that does not answer `docker exec` in 30 s reads as empty and is named, never waited on. Failed first: `test_a_container_that_does_not_answer_is_named_not_waited_on` (`KeyError: 'timeout'`: no bound was passed) (2026-12-19 09:42 ET)
