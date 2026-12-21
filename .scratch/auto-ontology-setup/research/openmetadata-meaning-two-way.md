# OpenMetadata: reading meaning and writing suggestions (two-way)

## Version and method

- Live server: **not reachable**. `curl http://127.0.0.1:8587/api/v1/system/version` fails (connection refused). The OpenMetadata containers (`edgartools-openmetadata-*`) are stopped. Nothing was started and nothing was written.
- Version used: **2.0.7**, the image pinned in `infra/openmetadata/docker-compose.yml` (`openmetadata/server:2.0.7`). This is the pinned version, not a version read from the running server. Unverified against the live server.
- Sources: OpenMetadata source at tag `2.0.7` (`raw.githubusercontent.com/open-metadata/OpenMetadata/2.0.7/...`), and docs at `docs.open-metadata.org/v2.0.x/deployment/upgrade/breaking-changes/collaboration`.
- Line numbers are not given: the fetch tool returned file contents without line numbers, so each citation is a file path plus a method or annotation name.
- The live OpenAPI spec (`/swagger`) was not checked because the server is down.

## 1. Table and column meaning: read

Paths below are relative to `openmetadata-service/src/main/java/org/openmetadata/service/resources/` at tag 2.0.7.

| Item | How to read | Source |
|---|---|---|
| Table by id | `GET /v1/tables/{id}?fields=...&include=non-deleted` | `databases/TableResource.java`, `get(...)` |
| Table by FQN | `GET /v1/tables/name/{fqn}?fields=...` | `databases/TableResource.java`, `getByName(...)` |
| Table list | `GET /v1/tables?database=&databaseSchema=&limit=&before=&after=` (no time filter) | `databases/TableResource.java`, `list(...)` |
| Description | Base field of the Table schema (`description`, markdown). Not in the `FIELDS` list, so no `fields=` value is needed. | `openmetadata-spec/.../entity/data/table.json` |
| Column description and tags | Columns are in the `columns` field (`fields=columns`). Each column has `description` and `tags`. | `table.json`, `column` definition |
| Tags and glossary terms | `fields=tags` returns `tags` as TagLabel objects. A glossary term is a TagLabel with `source: "Glossary"`; a classification tag has `source: "Classification"`. | `type/tagLabel.json` |
| Domains | `fields=domains`. If unset, the domain is inherited from the parent. | `table.json`, `TableResource` FIELDS |
| Owners | `fields=owners` (entity references). | `TableResource` FIELDS, `table.json` |
| Certification | Field `certification` in `table.json`, referencing the asset certification type. Not in `TableResource` FIELDS. How it is read (field or tag) was not confirmed. | `table.json` (unverified in code) |
| Version history | `GET /v1/tables/{id}/versions` and `/versions/{version}` (`major.minor`). | `TableResource.listVersions`, `getVersion` |

Tables changed since a time (incremental reads):
- `GET /v1/events?entityUpdated=table&timestamp=<epoch_ms>&endTs=<epoch_ms>&limit=<1..1000>&after=<cursor>`. Use `*` for every entity type. `timestamp` is required. The response is a `ResultList<ChangeEvent>`.
  Source: `events/EventResource.java`, `get(...)`.
- ChangeEvent fields include `entityId`, `entityType`, `eventType`, `userName`, `impersonatedBy`, `timestamp`, `previousVersion`, `currentVersion`, `changeDescription`. Source: `openmetadata-spec/.../type/changeEvent.json`.
- Event types include `entityCreated`, `entityUpdated`, `entityFieldsChanged`, `entitySoftDeleted`, `entityDeleted`, `entityRestored`, plus task and suggestion events. Source: `type/changeEventType.json` (26 values).
- Retention of events: not stated in the source. Unverified.

## 2. Glossary and terms: read

- Glossaries: `GET /v1/glossaries` (list, `limit`, `before`, `after`, `fields`), `/{id}`, `/name/{name}`, `/{id}/versions`. Default fields: `owners,tags,reviewers,usageCount,termCount,domains,extension`. Source: `glossary/GlossaryResource.java`.
- Terms: `GET /v1/glossaryTerms`
  - `list`: params `glossary`, `parent`, `fields`, `limit` (default 10), `before`, `after`, `include`, `directChildrenOf`, `entityStatus`.
  - `/search`: `q`, `glossary`, `parent`, `limit` (default 50), `offset`.
  - `/{id}`, `/byIds` (max 100 ids), `/name/{fqn}`.
  - `/{id}/assets` and `/name/{fqn}/assets`: which assets carry the term.
  - `/{id}/relationsGraph`: `depth` 1 to 5, `relationTypes`.
  - `/relationTypes/usage`, `/assets/counts`, `/name/{fqn}/export`.
  - Source: `glossary/GlossaryTermResource.java`.
- Term fields: `children`, `relatedTerms`, `reviewers`, `owners`, `tags`, `usageCount`, `domains` (`FIELDS` constant). Not applied by default: the `fields` parameters have no `@DefaultValue`.
- To find which tables carry a term: `GET /v1/glossaryTerms/name/{fqn}/assets` (or by id).

## 3. Writing a suggestion (steward accepts or rejects)

**The Suggestions API no longer exists at 2.0.7.**
- `/v1/suggestions` was removed in 2.0. The docs say: create is `POST /v1/tasks` with `type: Suggestion`; accept is `PUT /v1/tasks/{id}/suggestion/apply` followed by resolve; reject is `POST /v1/tasks/{id}/resolve` with a rejecting resolution.
  Source: `docs.open-metadata.org/v2.0.x/deployment/upgrade/breaking-changes/collaboration`.
- Confirmed in code: `resources/tasks/TaskResource.java` lists `POST /`, `GET /`, `GET /{id}`, `PATCH /{id}`, `POST /{id}/resolve`, `POST /{id}/close`, `PUT /{id}/suggestion/apply`, `POST /bulk` (Approve, Reject, Assign, UpdatePriority, Cancel), and comment endpoints.
- `resources/feeds/` has no suggestion resource. `openmetadata-spec/.../entity/feed/suggestion.json` still exists, but it is a legacy schema.
  - Its `oneOf` branches require the key `suggestionType`, while `properties` define only `type` (which refers to the enum `SuggestDescription` / `SuggestTagLabel`). `additionalProperties: false`. As written, no valid instance satisfies it. Treat it as dead schema, not a usable contract. Unverified whether anything still reads it.

**Task fields (docs):** required `id`, `name`, `category`, `type`, `status`, `createdBy`. Example shape:
```
{ "type": "Suggestion", "status": "Open", "about": {"type": "...", "id": "..."},
  "payload": {"fieldPath": "columns.<col>.description"} }
```
- `about` is an EntityReference object in 2.0, not an entity-link string (the 1.x entity link is migrated into `about` and `aboutFqnHash`). Source: `jdbi3/TaskRepository.java` (`computeAboutFqnHash`, `inheritDomainsFromTargetEntity`) and the docs page.
- The `category` to use for a suggestion, and the exact payload schema (`suggestionPayload`), were not confirmed. The schema files `entity/tasks/taskPayload.json` and `api/feed/createTask.json` returned 404 at tag 2.0.7. Unverified.
- Suggestion types in code: `SuggestionPayload.SuggestionType` = `DESCRIPTION`, `TAG`, `OWNER`, `TIER`, `DOMAIN`, `CUSTOM_PROPERTY` (`TaskRepository`, `getOperationForSuggestion`). Names `SuggestDescription` and `SuggestTagLabel` are not in 2.0.7 tasks code (they belong to the legacy schema).

**Accept and reject:**
- Accept: `PUT /v1/tasks/{id}/suggestion/apply` (`applySuggestion`). Requires a task of type Suggestion with a non-null payload. Calls the underlying resolve check, then approves via the workflow default transition. Which entity field is written is in `TaskWorkflowHandler.resolveTask`, which was not read. Unverified that it writes description or tags.
- Reject: `POST /v1/tasks/{id}/resolve` with `resolutionType: Rejected`, or `POST /v1/tasks/bulk` with `Reject`. The docs say `Rejected` is a `resolutionType` value.
- Close: `POST /v1/tasks/{id}/close`, a way to close without applying (creator or assignee).
- Status mapping (docs): Open/InProgress/Pending → Open; Completed/Approved → Accepted; Rejected/Cancelled/Failed → Rejected.

**Permissions:**
- Creating a task needs `CreateTask`. Resolving needs `ResolveTask`, `CloseTask` and `ReassignTask`. Source: docs collaboration page; `resources/feeds/FeedResource.java` (`authorizeThreadCreate`, `authorizeThreadEdit`).
- Per suggestion type, the check on the target entity is: DESCRIPTION → `EDIT_DESCRIPTION`, TAG → `EDIT_TAGS`, OWNER → `EDIT_OWNERS`, TIER → `EDIT_TIER`, DOMAIN → `EDIT_ALL`, CUSTOM_PROPERTY → `EDIT_CUSTOM_FIELDS`. Any of these, or `EDIT_ALL`, passes. Source: `TaskRepository` (`getOperationForSuggestion`, `checkPermissionsForResolveTask`).
- A task creator cannot approve their own task. Source: docs collaboration page.
- Application bots need the `CreateTask` operation (migration adds it to ApplicationBotPolicy). Custom policies are not backfilled. Source: docs.

**Can a suggestion carry a join/relationship or a worked SQL query?**
- Not as a Suggestion payload. The payload covers description, tags, owner, tier, domain and custom property on a fieldPath. No relationship or SQL type was found in the 2.0.7 task suggestion types.
- Nearest native place for a worked query: the **Query entity**. `/v1/queries` (`query/QueryResource.java`) supports create (`POST /`), PATCH, and a `queryUsedIn` link via `PUT /{id}/usage` (EDIT_ALL), `PUT /{id}/usedBy`, `PUT /{id}/users`. The `listQueries` filters are `entityId`, `entityType`, `service`. Whether `queryUsedIn` can be set in the create body was not confirmed (the mapper was not read).
- For a steward review of such a query: a task (type of `Suggestion` with a description payload on the table) or a conversation thread (`resources/feeds`, `POST /v1/feed`). Not verified that a thread carries a structured join.

## 4. Can a steward's UI edit be told apart from an API publisher's?

Findings:
- Each entity has `updatedBy` (string, user name) and `updatedAt` (epoch ms) on the current version. Source: `table.json`.
- Every version is kept: `GET /v1/tables/{id}/versions` and `/versions/{version}`. Each version carries its own `updatedBy`. Source: `TableResource.listVersions`/`getVersion`.
- `changeDescription` has `fieldsAdded`, `fieldsUpdated`, `fieldsDeleted`, `previousVersion`, and `changeSummary`. Each `fieldChange` has `name`, `oldValue`, `newValue` (JSON strings). It has no `updatedBy`, no `source`, and no flag for UI or API. Source: `type/entityHistory.json`.
- ChangeEvent has `userName` and `impersonatedBy` (bot acting for a user). Source: `changeEvent.json`.
- Conclusion: a publisher can see who last changed the entity (`updatedBy` on the current version, or `userName` on the change event) and what changed (`fieldsUpdated`). It cannot tell from the record whether the edit came from the UI or from an API call. A human who edits through the API looks the same as one who uses the UI.
- A publisher that wants to leave a steward's edit alone can: read the current version's `updatedBy` and `updatedAt`; compare the description with the value it last wrote; and skip the write if the field changed and the change was made by a non-bot user. Caveat: a publisher's own bot user name must be distinct, and this was not verified against a live server.

## Unverified

- Live server version and behaviour: server is down; 2.0.7 is the pinned version, not a read-back.
- Line numbers for each citation (fetch returned content without line numbers).
- Exact suggestion payload schema and the `category` value for a Suggestion task (`taskPayload.json` and `createTask.json` returned 404 at 2.0.7).
- Which entity field `applySuggestion` writes (`TaskWorkflowHandler.resolveTask` not read).
- Whether `certification` is a field or a tag on read (`table.json` field exists; `TableResource` does not list it in `FIELDS`).
- Whether `queryUsedIn` can be set on Query create.
- Change event retention.
- Whether the `suggestion.json` legacy schema is used by anything at 2.0.7.
- Whether `/swagger` (OpenAPI) at the running server matches these source files.
