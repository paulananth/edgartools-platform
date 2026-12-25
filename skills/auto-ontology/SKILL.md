---
name: auto-ontology
description: Guides safe NVIDIA AutoOntology initialization, reset, and read-only connection to this platform's MDM, RDM, and Silver stores. Use when installing, cleaning, connecting, or qualifying AutoOntology for edgartools-platform.
---

# AutoOntology setup for Bezalel

## Platform contract

AutoOntology sits above MDM, RDM, and Silver as a semantic discovery/query layer. MDM owns mastered identities and relationships; RDM owns approved code sets; Silver owns transaction facts and their master links. These are processing layers, not subject domains. AutoOntology is a consumer, never a writer, of those stores. Use [Data Platform connection rules](../data-platform/CONNECTIONS.md) to select each store and duty; do not derive one store URL from another or reuse worker, migration, or owner credentials.

OpenMetadata remains the catalog projection published from repository rules. AutoOntology does not replace `rules catalog publish`, write directly to OpenMetadata, or become a second business-definition source. Read [OpenMetadata](../openmetadata/SKILL.md) before changing its catalog.

The upstream [setup skill](https://github.com/NVIDIA/auto-ontology/blob/v1.4.0/skills/nvidia-ontology-setup/SKILL.md), [management skill](https://github.com/NVIDIA/auto-ontology/blob/v1.4.0/skills/nvidia-ontology-management/SKILL.md), and [query skill](https://github.com/NVIDIA/auto-ontology/blob/v1.4.0/skills/nvidia-ontology-query/SKILL.md) describe the product. Read the versions shipped with the selected release; rolling `main` is not proof of installed behavior. Upstream supports Helm and Docker Compose; it does not provide an `auto-ontology init` CLI. This skill defines the platform's init workflow; never invent a command.

The reference release is v1.4.0. Read upstream skills and docs at that tag, never `main`, and run the checkout at that tag.

## Source scope and repeatable sync

**The context layer is reality** (operator, 2026-12-21: "you cannot use kind and mdm internals in context layer context layer is
reality", "make this a rule for both rdm and mdm"). AutoOntology holds the real world: companies, securities, funds, people,
filings, holdings and the code sets the world defines. It never holds how the engine keeps them:

| Store | Reaches AutoOntology as | Never |
|---|---|---|
| MDM | The master views: one per type of real thing (company, security, person, fund), built from Gold's dimension list, each master once with its name and identifiers | The mastering tables, the migration record, a master's body, or an entity type as a value to filter on |
| RDM | The reference views: one per published code set the world defines (currencies, countries, exchanges, transaction codes) | RDM's own tables, or a code set that only classifies the engine's records, such as the kinds of master |
| Silver | Each table a committed source spec declares, and the relationships MDM builds | The engine's own tables: build checkpoints, changed partitions, set-aside rows, table specs and contexts, master bindings |

A question that needs an engine table to be answered is a gap in a view, never a reason to expose the table. The probe questions
are made only from what the context layer holds. [data-modeling GOLD](../data-modeling/GOLD.md) holds how each view is built.
The reader's tables are read from the database at each provisioning, so a
table added later is readable after the next one. Sampling authorization covers all of them.

**A CUSIP is stored and never shown** (operator, 2026-12-24). A source's `withheld` columns are not readable: the reader is granted no
such table and reads a view of it, without those columns, under the table's own name in the `<schema>_shown` schema. So a query names
the view, and a measure that needs a key for an unmastered holding uses the filing and line, never the CUSIP. A new column that holds a
CUSIP is added to `withheld` before the next provisioning; find one with a check-digit test over samples of every text column the
reader reads, printing counts only. A view holds its table: before a silver table is dropped or a column's type changes, drop that
schema and provision again.

Compare the imported table identities and the reader's effective SELECT privileges against the stores' relations, not only counts.
A database's extensions hold relations every login can read. The sync skips each relation outside the stores' schemas, whose names it
reads from the database, and the verifier fails while AutoOntology still lists one.
Keep generic selection and verification helpers in this skill's `scripts/` or the application package; `infra/` only wires the deployment.

**Where AutoOntology is, is given, never assumed.** `AUTO_ONTOLOGY_URL` is its web address for the feed, the MCP server and the semantic views; the verifier and
the scope sign in at `APP_URL` in the `--auto-env` file, AutoOntology's own `.env`, so set both to the same instance;
`AUTO_ONTOLOGY_DIR` is its checkout (the `.env` and compose files `catalog-services.sh` reads); `CATALOG_READER_ENV` is the
private reader login file. A script that needs one and is not given it stops and names it.

**AutoOntology imports only the master views, the reference views and Silver's source tables. Nothing else.** Rules,
Bookkeeping, Change Journal, raw captures, provider endpoints, Snowflake Gold
and OpenMetadata itself are excluded. The complete source list is
`infra/catalog-sources.json`; one entry is one database with one reader login and names the stores (schemas of that database) it reads. The verifier
requires the private reader file, active connection strings and imported
catalog database list to match that list exactly. Provisioning takes back what the reader was granted in a schema the list no
longer names, so a store dropped from the list stops being readable at the next sync.

The operator has authorized stored-value sampling and NVIDIA inference for
these stores. Apply that standing authorization on subsequent syncs.
Keep generated concepts as proposals until reviewed.

A table that repeats a thing for each filing of it, such as an amended yearly report, is also shown as a `latest` view
(`infra/catalog-sources.json`): one row each, from the latest filing, so a query never picks the report itself.

Use one SELECT-only source login for the database, holding CONNECT and SELECT on every relation of each store (a schema) its source names, the withheld tables excepted
(a local test store without TLS needs `--plain-loopback`), granted table by table, never a schema-wide or future-table grant. The provisioning
command proves the effective grants against the stores' relations. A reader file left by an earlier deployment that names another instance is set aside, kept, not adopted. A missing reader is provisioned by
the committed script through the original private migration-role file; it is
not a reason to ask for sampling authorization again or give AutoOntology a
worker/owner login. Existing application accounts and grants are preserved.
Reader URLs use the standard store variable names in
the file `CATALOG_READER_ENV` names, mode `0600`. All live URLs,
credentials and service settings stay in private local files.

**Only `sync-auto` saves a connection in AutoOntology.** A saved connection can skip tables; one in `CONNECTION_STRINGS` cannot. Without
Vault, AutoOntology stores it, password included, unencrypted in its own PostgreSQL database. The operator accepted that for the
SELECT-only reader while that database is reachable from this machine alone; any other login, or a database others can reach,
needs Vault configured first. A dump or volume copy of that database holds the password: keep it private. A saved connection carries no TLS setting,
so the sync refuses a remote source that accepts a connection without TLS.

```bash
bash infra/scripts/catalog-services.sh sync-auto
uv run --no-project --with 'psycopg[binary]' --with pyyaml python <SKILL_DIR>/scripts/catalog-auto-verify.py \
  --config infra/catalog-sources.json \
  --auto-env "$AUTO_ONTOLOGY_DIR/.env" \
  --reader-env "$CATALOG_READER_ENV"
```

The owner login is the hosted store's `owner.env` in the private configuration folder (`CATALOG_OWNER_ENV` names
another). The sync provisions the reader, recreates the web application and backend, saves the connection with the tables to skip
([catalog-scope.py](scripts/catalog-scope.py)), then recreates the ingestion service, which imports as it starts and removes the skipped tables it held.
The tables to skip are fixed until the next sync: sync again when a database gains an extension, and after a `POST /ingest/delete`, which
deletes the saved connection too, so the next import reads everything. The import samples every column again and clears the primary keys, so after a sync run `feed`, which clears the CUSIP samples, and [`semantic_views.py apply`](../semantic-views/SKILL.md#put-it-in-and-check-it). Set `CATALOG_SOURCES_CONFIG` to select another source list; `CATALOG_READER_ENV` and `AUTO_ONTOLOGY_DIR` are always
given. The owner file is used only by provisioning; AutoOntology receives only the dedicated reader URLs. The
sync recreates the three application containers with the existing images, preserving volumes, source stores and other
containers. Check the configured database host port against the existing application Postgres container before running it. The import and the feed embed every text, so first prove the embedding model answers ([its check](../model-gateway/SKILL.md#serve-the-embedding-model-on-this-machine)).

**A table or view taken from the reader stays in AutoOntology** until it is imported again, and leaves its generated terms
behind. Provision the reader, `sync-auto`, `feed`, apply the [semantic views](../semantic-views/SKILL.md), then, when no
compilation runs, verify with `--remove-left-over`.

**Recreate the containers only through `catalog-services.sh`.** It loads the checkout's `docker-compose.override.yml`
beside the upstream file, as every start must: a recreate with the upstream file alone publishes the upstream ports.
The override sets ports only; a `CONNECTION_STRINGS` line in it would replace the readers in `.env`, and the containers
would run with no source connection. The verifier reads `CONNECTION_STRINGS` from the running containers, not the file,
and names any container without the approved readers.

Problem: a healthy installation imported tables while storing zero searchable
embeddings. Root cause: upstream example API-key overrides masked the working
default NVIDIA key. Fix: replace placeholder overrides with the configured
default key and require a synthetic embedding request to succeed before sync.
Lesson: catalog counts and a successful ingestion log do not prove search
readiness. Verify exact live table/column counts and persisted embeddings for
each source, plus zero effective reader write privileges and TLS.

**A deleted table leaves its generated terms and attributes behind**, and no AutoOntology route deletes them afterwards (an import ignores
them, a semantic reset keeps them), while they still take places in a question's search. The verifier counts them (`left_over`) and fails until
they are gone; run it again with `--remove-left-over`, while no compilation runs, to delete exactly those, and their search rows, from
AutoOntology's own database. A generated, uncertified SQL attribute whose statement names one of the database's schemas that is not a store counts too, as a store
taken out of the source leaves them; its removal takes the terms only such attributes used. A term that a person certified
or imported, or that a SQL attribute uses, is kept and not counted, and so is a SQL attribute a person wrote or certified.

The verification command reports semantic compilation separately. To start it
after catalog/embedding verification passes, add `--enable-compilation`. This
uses the supported settings API; it is not a reset. Record the run outcome and
query qualification separately from catalog import. Check a running compilation
at the repository's 30-minute interval, with a deadline and an exit on success
or failure.

## Query and API boundary

What follows is what the checked upstream documentation says; verify it against the pinned release's own OpenAPI, MCP and setup pages
before relying on it (`main` is no release pin).

- **Agents query through the MCP server.** It exposes a short allow-list of semantic reads and query tools and changes no catalog or underlying database. The REST routes are not read-only: editing a term, column or SQL attribute changes AutoOntology's semantic model (treat it
  as a proposal, never as a platform-authoritative change); creating a connection stores it and triggers ingestion on a best-effort basis; a model import
  replaces by default (take a scoped backup, import into an isolated target, compare an exact re-export); resetting the compiled layer
  deletes and rebuilds compiled state across its databases and is never routine cleanup. Keep the manage, edit, import and reset
  permissions out of ordinary query clients; an API token acts as its owner, and route permissions still apply.
- **A model file imports the same in the native and the Apache Ossie format.** Scope the export to the catalog database ids, and give a
  primary key as column names. A replacing import updates terms and column attributes, not table or column descriptions (the Ossie file holds those
  only inside its embedded native document). A term whose description is certified (`description_certified`, set by a term update) keeps its
  stored text, and the import answers 200 with the kept and the offered text in `summary.conflicts`. Import with `embed=false` where no model key is set.
- **The public contract is the web application's.** The backend and ingestion services stay internal and unexposed.
- **Ready means compiled semantics and a live source connection.** A non-empty catalog or a compiled layer alone does not show that SQL
  runs. Ask one answerable and one unsupported question, read the generated SQL and the returned rows (a chat answer returns at most 100
  rows, with truncation metadata), and validate scope before any claim.
- **An approved definition becomes canonical in the repository,** reviewed into its owning rules and published by the existing publisher;
  there is no documented synchronization from AutoOntology to the catalog.

## Check a running AutoOntology

Asked whether AutoOntology is up to date, connected or ready, run all six from a checkout with the rules assembled. They are
independent, so run them at once. None needs the operator's word: they change nothing.
`status` reads with the saved token, which only the operator can renew (`token`), and knows the pending edits of this machine only.

| Question | Command | Complete when |
|---|---|---|
| Does it hold every table and column, searchable, from the approved login? | `catalog-auto-verify.py` ([arguments](#source-scope-and-repeatable-sync)) | exit 0 |
| Does its search use the model that made its vectors? | `embedding.py check` for both containers ([model-gateway](../model-gateway/SKILL.md#serve-the-embedding-model-on-this-machine)) | `PASS` |
| Are our definitions in it? | `catalog-feed-apply.py status --schema <schema>` ([how to run it](#feed-definitions-what-an-insight-claims)) | exit 0 |
| Does it hold our keys, joins, metrics and worked queries? | [`semantic_views.py check`](../semantic-views/SKILL.md#put-it-in-and-check-it) | exit 0 |
| Can an agent connect? | `mcp-server.py check`, then the signed-in agent's `check_readiness` ([set up the MCP server](#set-up-the-mcp-server)) | `PASS`, and ready |
| What have its models cost, and were any calls refused? | `gateway.py usage --since <ET day>` ([model usage](../model-gateway/SKILL.md#answer-a-model-usage-question)) | no `refused` since the plan's last reset |

Report the six answers separately, each with its numbers; "connected" alone hides which one is meant. A complete import says nothing about joins.

**Reading `status`.** A table outside the Certified ones keeps the model's own text, and `definitions_out_of_date` does not count it.
AutoOntology infers joins itself, so one it holds that we did not declare is a proposal.

## Set up the MCP server

An agent asks through AutoOntology's MCP server: a client of the web application that only reads, holds no credential, and runs each
call as the person who signed in. One script runs it on this machine, from the reference release, on the loopback address:

```sh
mcp() { uv run --no-project python <this skill's folder>/scripts/mcp-server.py "$@"; }
mcp init     # once, and after the reference release changes: installs it in its own environment
mcp up       # and again after the machine restarts: the containers come back by themselves, this does not
mcp check
claude mcp add --transport http auto-ontology http://localhost:3003/mcp   # once for each project
```

Then the operator signs in, in their own terminal: `claude mcp login auto-ontology` opens AutoOntology's sign-in page; `/mcp` in a running
session reconnects it. Prove it with `check_readiness`, which must report a compiled layer and a live source connection, before any question.

| Symptom | Cause | Fix |
|---|---|---|
| `Needs authentication` | Nobody has signed in from this agent, or the grant ended | The operator signs in |
| The agent cannot connect | The server is down, as after a restart | `mcp up`, then `mcp check` |
| "Protected resource does not match" | The agent was given `127.0.0.1`; a token is bound to the exact address | Register `http://localhost:3003/mcp` |
| A token is refused after a sign-in | The web application's `AUTO_ONTOLOGY_MCP_PUBLIC_URL` names another address | Make it `http://localhost:3003`, then `catalog-services.sh sync-auto` |
| `up` says another service holds the port | One started by hand | Stop that process, then `mcp up` |

## Resource ownership and evidence

An image cache is not a running deployment. For local Compose, confirm active containers with `docker ps`; image labels show build/project provenance, while container labels identify the owning worktree or Compose project. Treat a cached AutoOntology image, pgvector image, or pgAdmin image as unused until a running container and Compose project prove otherwise. Keep AutoOntology's application images and volumes separate from OpenMetadata's server, metadata database, and search images.

## Local Compose secrets

Clone `NVIDIA/auto-ontology` outside this repository. Compose in that checkout is the installer. Keep a mode `0600`, gitignored `.env` there and in this repository. Copy the required keys into the checkout without printing them.

Required keys: `AUTH_SECRET`, `APP_URL`, `AUTO_ONTOLOGY_ADMIN_EMAIL`, `AUTO_ONTOLOGY_ADMIN_PASSWORD`, `POSTGRES_PASSWORD`, `PGADMIN_PASSWORD`, and `DEFAULT_MODELS_API_KEY`. Generate the first six when missing. The admin email must be an address Better Auth accepts; `@localhost` is rejected at sign-in even after the account is seeded. Recreate the frontend after changing it so seed-admin runs again. The operator sets the NVIDIA key in their own terminal. The default stack calls NVIDIA NIM and needs an `nvapi-` key; a role runs on a ChatGPT plan, OpenAI or Anthropic model, and the embedding model on this machine, through the [model gateway](../model-gateway/SKILL.md). Prove acceptance with the models endpoint status only. Never print the key or the response body.

For a laptop, set `APP_URL` to `http://127.0.0.1:3000`. Do not publish that origin beyond localhost unless the operator asks for that exact exposure.

Blank `CONNECTION_STRINGS` in `.env`, copied from the upstream example, before the first start; `sync-auto` writes the readers there. A placeholder sample database is not an approved source. Leave it empty until a scoped synthetic source, or a separately approved MDM, RDM, or Silver source, exists. Check host ports `3000`, `3001`, `3002`, `5050`, and `POSTGRES_PORT`, and the fixed container names, before Compose. Do not stop another stack to free them. Start and stop the sibling stack through `bash infra/scripts/catalog-services.sh start|stop`, with `AUTO_ONTOLOGY_DIR` set to its checkout wherever it is.


## Keep a question fast

`infra/auto-ontology/compose.yml` holds this platform's settings and every start loads it. It turns off the row count
AutoOntology takes of each candidate table before writing a query (`TEXT_TO_SQL_REACT_SIBLINGS`): counting a master view reads
every master, takes seconds to minutes, and tells the model nothing.

When questions are slow, find where one question's time goes before changing anything: its model calls (the gateway's usage
log), then the gaps between the application log's lines. Then time the declared answer queries alone
([performance-tuning](../performance-tuning/SKILL.md)). Asking several at once is faster in total than one at a time.

- Before a graded run, stop the containers it does not use (the catalog, load monitoring): they share the machine.
- Count a time limit hit by its `run_sql failed` or chat failure line. One hit prints the words on several traceback lines.
- Change a server setting only for a wait the store shows (locks, spill to disk, connections near the limit), read with
  [database-monitoring](../database-monitoring/SKILL.md). Add a cache only when the same work is measured twice.

## Initialize (preserve by default)

1. Establish the exact target, deployment mode, pinned release/chart, public URL, current resource owner, and whether this is a new install or a reset. Inspect the existing target before changing it. If any value is unknown, stop before writes.
2. Keep AutoOntology's own application/ontology/vector state in storage separate from the MDM, RDM, and Silver databases. Never point its migrations at a platform store. Use private mode-0600 configuration for credentials; never place secrets in chat, command arguments, logs, or Git.
3. Use a disposable, invented-data target first. Read the selected release's ingestion behavior: AutoOntology may profile columns and sample values, generate embeddings, and call NVIDIA NIM. Obtain explicit approval for any external inference request and verify what data leaves the selected environment.
4. Before adding platform sources, obtain separate SELECT-only credentials scoped to the approved MDM, RDM, and Silver databases/tables. Do not use a duty file's runtime credentials (`DATA_URL`, `CONTROL_URL`, `CONFIG_URL`) as AutoOntology credentials. When a reader is missing, use the generic provisioning workflow above with the private migration-role file. Stop only if a bounded SELECT-only reader cannot be provisioned; preserve existing application grants.
5. Verify the selected release's schema/table allowlists and sample-value controls. Upstream documents that environment `CONNECTION_STRINGS` has no table filters and that full table-level scoping is not yet guaranteed. For PostgreSQL, bound visibility with the dedicated role grants and verify the imported database inventory against the approved configuration. Apply the standing sampling authorization above. If a narrower table scope is required, prove it before ingestion; environment connections have no table-filter guarantee.
6. Follow the matching upstream Helm or Compose procedure. For Compose, inspect fixed `container_name` values and host ports first: the upstream stack uses PostgreSQL, UI, backend, ingestion, and pgAdmin ports and can collide with existing containers. Use a reviewed, version-matched override or an isolated target; never stop or reconfigure shared platform containers to make it fit.
7. Connect only the approved MDM, RDM, and Silver inputs. Rules, Bookkeeping, Change Journal, raw source/capture stores and Snowflake Gold are excluded.

Catalog sync completion: the deployment is healthy; the exact configured final-table identities match each imported source inventory with no internal or stale tables; table/column counts and embeddings match that scope; and source roles have TLS, only approved table reads and zero write privileges. Semantic compilation and query qualification are separate: require successful compilation and a synthetic positive/unsupported query before claiming query readiness.

## Reset and initialize (destructive)

Reset means delete **all state owned by the exact AutoOntology instance**—its ontology, connections, users/settings, application database, indexes, and vectors—then initialize it again. It never means clear MDM, RDM, Silver, OpenMetadata, or any shared platform volume.

1. Identify the exact Compose project or Helm release/namespace and enumerate the containers, database, PVCs/volumes, and external connections it owns. Prove no MDM/RDM/Silver data shares the deletion target. If ownership or volume contents are uncertain, stop.
2. State exactly what will be deleted and where. Obtain immediate confirmation for that target and scope before deletion. An earlier general request to "clean everything" does not authorize a different instance or shared volume.
3. Use only the selected release's documented reset/uninstall path. Upstream `docker compose down -v` and `helm uninstall` delete AutoOntology persistent data; do not run global Docker prune, remove unrelated volumes, or delete a shared PostgreSQL cluster.
4. Verify the old AutoOntology state is absent, then follow **Initialize**. Keep the reset repeatable and scoped; preserve platform databases and OpenMetadata volumes.

## Feed definitions; what an insight claims

AutoOntology writes its own term and column descriptions with a model unless it is given them, so it is fed from the inventory
([the adapter contract](../data-catalog/references/PORTABILITY.md#what-a-destination-adapter-does)); a model-written description
is a proposal. Nobody certifies a description inside AutoOntology: the rules own it, and the feed writes over one certified there.
AutoOntology has no quality object, so an insight claims one thing: every table it read was Certified when read
([Governed Dataset](../data-platform/GOVERNED.md)).

On an import, read `summary.conflicts` every time: a conflict returns status 200. `replace` updates term and attribute
descriptions only; a table or column description is written once, when its row is created.

**Every value of a code column is shown (25 or fewer distinct text values).** The model that writes a query sees only five of a
column's values, so the rest are said where it reads them: each value with what it means in the column's definition, within 160
characters (the cut), or, for a list too long for that or a column no silver spec defines, in the model's instructions
([semantic-views](../semantic-views/SKILL.md#declare-a-domain)). Values come from the rules, code sets or a form's published choices, never copied from filers'
text: a free-text column is no code column. The feed report's `values_not_in_definition` names each column to check against this.

**Feed a running AutoOntology** with one command, from a checkout with the rules assembled:

```sh
export PYTHONPATH=.; run() { uv run --no-project --with pyyaml --with sqlalchemy --with 'psycopg[binary]' python <this skill's folder>/scripts/catalog-feed-apply.py "$@"; }
run token                    # the operator, in their own terminal: signs in at hidden prompts, saves a 7-day token privately
run feed --schema <schema>   # backs up, writes the definitions, reads them back
run restore <backup>         # puts a backup's descriptions back
run status --schema <schema> # changes nothing: what is out of date
```

- **Get the operator's word before `feed` or `restore` on a live target.** Each first clears the samples of every
  text column that holds a CUSIP, then edits descriptions, one at a time. AutoOntology sends each edited item's text to the embedding
  model: names, descriptions and the sample values it still holds. Importing or profiling a table again brings its samples back. An edit also
  marks its term as generated and edited by the token's owner; a restore puts the text back, not those marks.
- **Complete** means exit 0 (`pending`, `not_imported`, `not_found` and `differ_when_read_back` are 0) and no `Failed to refresh`
  line in the backend's log since the run began: AutoOntology answers success when a term's index was not refreshed, and only its log
  tells. If there is one, save the log since the run began and run the same command again with `--refused <log>`: it sends the
  items those lines name, and no other. Never resend everything: an edit takes seconds, and there are thousands.

  ```sh
  docker logs --since <minutes>m auto-ontology > <log> 2>&1
  run feed --schema <schema> --refused <log>
  ```
- **One `feed` or `restore` at a time for an address:** two would share its pending file, and the last to finish would clear it.
- **After a failure, run the same command again.** An edit saves its text before it refreshes the search index, so a failed one looks
  written; the script keeps the run's edits in a pending file for that address and sends them all again.
- A token acts as its owner, so its owner needs `catalog:edit`. Delete it under Account, API tokens, once it is no longer needed.

**What the feed writes:** for each Certified table in the schema, its own and its columns' descriptions where the inventory defines
them, whether or not a term carries the column; each term of that table alone (two terms of one table get the same definition); and each attribute of its columns, also
inside a term that spans several tables, whose own description stays.

**The reference views are fed from RDM** (`feed --schema reference`, with a login that reads RDM sourced): each view's description is
its code set's name, definition and authority as RDM holds them, and each column's is RDM's own column comment. A code set RDM does
not describe stops the feed; the fix is in RDM and in what rebuilds it, never text typed into AutoOntology or kept beside the feed.

**What it leaves alone:** a table that is not Certified, the MDM
and RDM tables (the inventory defines none), and a column no term carries gains no attribute. Keys, joins and metrics are the [semantic-views](../semantic-views/SKILL.md) skill's.

**Plan only** (no request), from a saved native export; the report names every table and column left out:

```sh
uv run --no-project --with pyyaml --with sqlalchemy --with 'psycopg[binary]' python <this skill's folder>/scripts/catalog-feed.py <export.yaml> --schema <schema> --rules install/rules --out <folder>
```

## Qualify an import on a throwaway stack

Use a copy of the upstream Compose file with its own project name, volume, container names, host ports and image tags (a build
must not retag the running image), the model addresses pointed at a dead local port, invented data, and `--env-file` for its
variables. Sign in as the generated bootstrap admin, make an API token (`POST /api/api-tokens` needs a session), import with
`replace` and `embed` off, import again changed, and read back with `POST /api/model/export`. A table's or column's description edit re-embeds and
answers 500 while the model address is dead (a term's answers 200 with its index stale): to try `feed`, point the embedding address at a stand-in that answers vectors of the column's
size. Such vectors prove the writes, never the search. When done, `down -v`, then remove the env file and any image built for it.

## Verify and hand off

Read back AutoOntology's source inventory, semantic model, relationships, and readiness through the selected release's supported API/MCP/UI. Test one positive and one unsupported question with invented or specifically approved data; inspect generated SQL and returned rows before presenting a claim. Confirm the platform stores remain unchanged and that AutoOntology has no write grants. Record the exact release, target, source scopes, verification outcomes, and any unsupported mappings without logging credentials or real record values.

For HTTP query qualification, use the authenticated Next.js gateway's
`POST /api/chat/completions` SSE stream, consume through `[DONE]`, and compare
the final `result.answer.sql_code` and `sql_response_from_db` with the approved
expected query and rows. A synthetic stream fixture tests the client only; it
does not prove that live SQL ran or returned those rows.

Treat generated concepts, joins, and SQL attributes as proposals until reviewed against repository definitions and evidence. Preserve provenance and relationship direction. Do not publish AutoOntology edits into OpenMetadata or rules automatically; route an approved business-definition change through its owning repository rules and existing publisher.

## Lessons

- **Compare names to the expected set, never a count to a count.** An extension's own relations are readable by every login, so a check that counts every readable relation, or every embedding of the database, passes while store tables are missing. The verifier compares the stores' tables by name and column count, requires each store table and column to be embedded by its catalog id (an embedding's `id` is the catalog object's), and fails on any relation outside the stores (`outside_the_stores`).
- **The owner login cannot revoke on a schema it does not own.** The hosted instance's extension schemas belong to its platform role; `REVOKE` by another login only warns and changes nothing. Read the grants back after any revoke before trusting it. What cannot be revoked is skipped at import.
- **A store's schemas share one database.** One source is one database and one login; it names its stores (`stores`), and the relations come from the database at each provisioning, so a table added later is readable after the next one.
- **A script that holds a connection URL catches its errors and prints the error's type.** A driver's traceback quotes the URL, password included.
- **Remove a catalog database through the ingestion service** (`POST /ingest/delete?database_name=<name>`, 202), not the connection route: a database that came from an import has no connection, so the connection route answers 404.
- **A recorded compilation success does not mean the descriptions were written.** Problem: compilation can record a success while column-description batches failed (the model service answering `[400] DEGRADED function cannot be invoked`, or `429`), and a second run changes nothing. Root cause: a failed batch logs "proceeding without them" and the run still ends in success; a degraded model function is not cured by a retry. Fix: read the cause in the ingestion log (`429` waits, `DEGRADED` does not), export the model before and after (`POST /api/model/export` with the catalog database id) and count the described columns and tables, and re-run only when the model function answers. Lesson: count the descriptions, not the status.
- **Feed the inventory before relying on the model.** On the hosted data, the feed's plan covers the Certified silver tables (their table and column definitions, from the inventory, which is authoritative) and none of the other tables; where the two differ the model's text was a guess (a column that records which file a row came from was described as a regulatory classification). The model describes what the feed does not cover, as a proposal.
- **Saved is not shown.** Problem: rules that read back complete changed no answer. Root cause: the application cuts each search result
  before the model reads it (in the reference release, a table's, column's or worked query's description to 160 characters and its SQL
  to 500, as constants of `retrieval/text_to_sql/react/catalog.py`), and a check of what is stored passes all the same. Fix: put what every
  answer must keep in the organization instruction, which arrives whole, and open a description with the fact that decides an answer.
  Lesson: prove a rule by an answer whose query follows it, and read these limits again when the release changes.
