# Bezalel data platform

**Turn captured financial data into consistent identities, traceable facts and
discoverable datasets.** Bezalel helps people and agents understand
what a source contains, agree how to interpret it, and produce data whose origin
and processing decisions can be explained.

The platform combines **master data management (MDM)**, **reference data
management (RDM)**, source-shaped **silver tables**, a **Data Catalog** and
**Gold**, the views consumers read in Snowflake. The engine and workflows are
configured through versioned rules. The platform itself is the **core**, which
names no domain; a domain is an **ark** installed beside it. The one ark in this
repository is the **finance ark**: its sources cover SEC EDGAR, IAPD Form ADV and
GLEIF, with captured OpenFIGI answers supporting security-identifier enrichment
([the core and its arks](CONTEXT.md#the-core-and-its-arks)).

## For executives: what this delivers

| Business need | How the platform addresses it |
| --- | --- |
| Recognize the same entity across sources | Mastering links source records to stable identities under approved identifier and matching rules. |
| Explain which facts to trust | Field selection follows declared source priorities; the winning source and competing evidence remain traceable. |
| Discover and understand available data | The catalog describes sources, fields, quality rules, reference code sets and source-to-master lineage. |
| Add a source with repeatable controls | Skills guide profiling, modeling, mapping, testing and operator approval before activation. |
| Recover interrupted processing | Bookkeeping freezes the work, manages leases and retries, and requires independent read-back verification. |
| Avoid unnecessary reprocessing | Change Journal evidence lets each step skip a file it already handled with the same content. |

**Current scope:** configured reading, mastering and silver landing run through
the `bezalel` command and independent workers. Local PostgreSQL is used for
qualification; the hosted operational store is PostgreSQL on Snowflake (Snowflake
Postgres or Databricks Lakebase), loaded on AWS. One managed mirror copies the
MDM, RDM and silver tables its record lists into Snowflake, and Gold is dbt views
over that mirror ([hosted mirroring](skills/data-platform/HOSTED-MIRRORING.md)).
Source qualification, operator activation and cloud deployment are separate
gates.

**Reading paths:** [Sources](#sources-in-the-repository) · [Architecture](#architecture) · [Roles and skills](#data-organization-and-skills-by-role) · [Skills](#how-the-skills-work)
· [Onboard a source](#onboard-a-brand-new-data-source) · [Rules guide](#rules-an-easy-guide) · [MDM implementation](#implementing-and-operating-mdm)
· [Mastering](#how-mastering-works) · [Data Catalog](#how-the-data-catalog-is-built)
· [Getting started](#getting-started) · [Technical references](#repository-guide)

## Sources in the repository

These definitions make up the **finance ark**, the collection of entity types and sources installed beside the core. There are **23 source definitions and 22 Dataset Contracts**
under [arks/finance/sources](arks/finance/sources). A source folder describes a feed; a
Dataset Contract describes one record type mapped from it. One provider or
captured delivery can therefore support several contracts, and a source that only
fills silver tables (company facts, filings, IPOs, prospectuses, registrations
and 13F filings) declares none.

| Source definition | What its rules describe |
| --- | --- |
| [SEC Company submissions](arks/finance/sources/sec.company/source.yaml) | Company evidence and identity from SEC submissions documents. |
| [SEC Person submissions](arks/finance/sources/sec.submissions.person/source.yaml) | Person evidence from the same submissions family, under separate classification and mapping rules. |
| [GLEIF](arks/finance/sources/gleif/source.yaml) | Legal-entity evidence, accounting-parent relationships and reporting exceptions. |
| [IAPD Form ADV](arks/finance/sources/iapd.adv/source.yaml) | Adviser filings and custodians mapped to Company identities; custody amounts remain separate facts. |
| [SEC ownership, Forms 3/4/5](arks/finance/sources/sec.ownership/source.yaml) | Reporting-owner identities and dated links to issuers. Transaction-table and pipeline work have separate qualification requirements. |
| [SEC 13F information tables](arks/finance/sources/sec.thirteenf.securities/source.yaml) | Security evidence keyed by CUSIP, keeping the filed issuer name and security title. |
| [SEC N-PORT registrants](arks/finance/sources/sec.nport.registrant/source.yaml) | Filing registrants mapped to Company by CIK, retaining the latest filing's name and address together. |
| [SEC N-PORT securities](arks/finance/sources/sec.nport.security/source.yaml) | Security evidence through separate CUSIP and ISIN-only Dataset Contracts. |
| [SEC N-PORT fund series](arks/finance/sources/sec.nport.fund/source.yaml) | Fund Structure evidence by SEC series ID, keeping the series LEI and the registrant CIK as lookup references. |
| [SEC N-CEN](arks/finance/sources/sec.ncen.fund/source.yaml) (registrant, fund, adviser, class, director and compliance officer sources) | Fund series, registrants, advisers, share classes and officers reported on Form N-CEN; each source is its own folder. |
| [IAPD Form ADV funds](arks/finance/sources/iapd.adv.fund/source.yaml) | Private funds an adviser reports. |
| Silver-only sources: [company facts](arks/finance/sources/sec.company-facts), [filings](arks/finance/sources/sec.filing), [IPOs](arks/finance/sources/sec.ipo), [prospectuses](arks/finance/sources/sec.prospectus), [registrations](arks/finance/sources/sec.registration), [13F filings](arks/finance/sources/sec.thirteenf.filings) | Source-shaped silver tables; they master nothing. |

N-PORT's registrant, fund series and held security describe different subjects.
They do not become one identity because they appear in the same filing. The
current Fund rules leave the subfund relationship for later evidence of its
start date; they do not infer it from the registrant CIK alone.

[OpenFIGI](arks/finance/sources/openfigi/source.yaml) masters Securities from captured
mapping answers: each answer carries the CUSIP or ISIN asked and every listing's
FIGI, so N-PORT's and 13F's records join the same Security by any of them.

**These are committed definitions, not a list of live services.** Each feed
needs its own captured-file tests, applicable proving run, operator approval,
activation and verified execution. A source file, catalog entry or successful
test does not by itself establish a live deployment.

## Architecture

The platform keeps three kinds of responsibility clear: **Rules describe what
should happen; workers do the work; stores retain and enforce the result.**

![Processing and durable data architecture](docs/diagrams/project-architecture/processing.svg)

The configured processing path starts with captured files.
Destinations show responsibilities: MDM, RDM and silver are the stores a load
writes; the managed mirror copies their listed tables to Snowflake, where Gold
is dbt views over the mirror.

### Project architecture views

These source-backed views expand the overview into processing, work control
and serving. They describe committed code and configuration, not live deployment
or source readiness. Download an HTML viewer and open it locally for interactive
exploration; GitHub displays the SVG previews below.

**Processing and durable data** — captured evidence, the source engine, mastering,
relational silver, the managed mirror, Gold and agent context.

![Processing and durable data architecture](docs/diagrams/project-architecture/processing.svg)

[Interactive HTML](docs/diagrams/project-architecture/processing.html) ·
[Diagram source](docs/diagrams/project-architecture/processing.json)

**Rules, work control and verification** — versioned rules and reference data,
load preparation, Bookkeeping, its workers, and the Change Journal.

![Rules, work control and verification architecture](docs/diagrams/project-architecture/work-control.svg)

[Interactive HTML](docs/diagrams/project-architecture/work-control.html) ·
[Diagram source](docs/diagrams/project-architecture/work-control.json)

[Evidence and regeneration](docs/diagrams/project-architecture/README.md)

### Follow one source through the platform

1. **Keep the evidence.** Capture retains the original, hash-verified file as
   a Bronze Artifact. Configured processing can start from files already
   captured; live acquisition has its own qualification and approval.
2. **Understand it.** Profiling identifies parts, record keys, relationships,
   time fields, sensitivity, quality requirements and reference code sets.
   The operator approves the findings.
3. **Describe the processing.** A Source Contract declares how to read the
   file. Its Dataset Contracts map records into MDM; quality and mastering
   policies state checks, matching and field priorities. Operators approve
   exact tested Rules versions and separately authorize activation.
4. **Read and organize.** The configured Rust engine, called through Python,
   extracts rows. Configured combination and reduction can join extracts or
   produce one record per declared key across a complete input set.
5. **Land the appropriate result.** MDM holds identities and relationships;
   RDM holds approved code sets, hierarchies and crosswalks; silver holds
   source-shaped rows with links to MDM where available, and derived silver
   tables (line items, measures) are built from other silver tables as their
   specs declare. A source may need several of these destinations.
6. **Check and expose it.** Each worker reads back what it wrote and reports
   its checks; Bookkeeping then completes the unit. MDM publishes
   committed changes to consumers, the managed mirror carries the final tables
   to Snowflake for Gold, the Data Catalog exposes metadata, and the `context`
   command exposes bounded answers from the data stores.

### Control and storage

These services sit beside the processing path rather than forming extra
transformation steps. Their PostgreSQL stores have separate ownership and roles.

| Component | Owns |
| --- | --- |
| **Rules** | Versioned contracts and policies, test evidence, approval and activation records. A YAML file alone grants no execution authority. |
| **Bookkeeping** | Frozen work manifests, dependencies, leases, retries, verification and run completion. A worker report alone cannot complete a unit. |
| **Change Journal** | Durable processing and delivery evidence. Application code uses it to decide whether a file needs processing; the journal does not interpret source fields or schedule work. |
| **MDM** | Source evidence, stable identities, bindings, field provenance, relationships, decisions and history. |
| **RDM** | Code meanings, published versions, code hierarchies and crosswalks. Readings can pin an exact published version. |
| **Silver** | Registered table specifications and source-shaped rows. Unmastered rows retain their source key and an empty MDM link; links can be refreshed later. |
| **Managed mirror and Gold** | One Snowflake copy of the final MDM, RDM and silver tables its record lists, kept current by Snowflake; Gold is the dbt views consumers read, built only over mirrored tables. |

Bookkeeping answers **“Where did this run stop?”** Change Journal evidence
helps answer **“Has this step already processed this file?”**
A changed reading or shared input reaches a processed file only through a forced
run (`--all`). This decision is at file/source level, not field level.

### Runtime responsibilities

| Technology | Responsibility |
| --- | --- |
| **Rust** | Generic configured computation. Implemented native paths include reading, projection, coercion, validation, combination, reduction, accepted identity replay and field-ranking kernels. |
| **Python** | CLI, orchestration, integrations, database clients, retries, verification and custom functions. Some matching, relationship and value-materialization work remains Python; the responsibility map distinguishes current owners from proposed ports. |
| **PostgreSQL** | Durable storage, indexed retrieval, constraints, transactions, lease/freshness checks and history. It validates conditions against authoritative shared state before committing. |
| **AWS** | Captured objects in S3; a hosted load runs on AWS Step Functions with one Fargate task from the one loader image in ECR. |

The rule is **prepare in code; validate and commit at the destination**.
See the [runtime responsibility map](docs/architecture/runtime-responsibilities.md)
for implementation evidence and qualification boundaries. No separate graph
database is required for MDM's relationship or agent-context reads.

## Data organization and skills by role

A modern data organization turns disparate source data into trusted datasets,
reports, predictive models and production AI applications. Each stage pairs
**design and discovery** with **engineering and production**: one role explores
and defines the result; its partner automates, operates and verifies it.

**Lifecycle:** ingestion and pipelines → storage, cleaning and modeling → BI
and reporting → advanced analytics and AI. This is a responsibility map, not a
mandatory execution sequence: analytics can also consume governed Silver data.

![Reference data organization and role skill availability](docs/diagrams/data-organization/organization.svg)

[Interactive Archify organization chart](docs/diagrams/data-organization/organization.html)
· [Diagram source and regeneration](docs/diagrams/data-organization/README.md)

The CDO / Head of Data & AI coordinates the three functions. Within each
function, the two roles are peers; the chart does not imply that engineers
report to discovery roles. It is an illustrative organization, not a staffing
claim. Existing operator approvals and skill handoffs retain their authority.

| Stage and role | Responsibility and professional skills | Available repository skills | Coverage boundary |
| --- | --- | --- | --- |
| **1–2 · Data Architect** — design | Storage architecture, schema and dimensional design, identity, governance and lineage. | [data-platform](skills/data-platform/SKILL.md), [data-profiling](skills/data-profiling/SKILL.md), [data-modeling](skills/data-modeling/SKILL.md), [data-governance](skills/data-governance/SKILL.md), [data-catalog](skills/data-catalog/SKILL.md), [mdm-data-publication](skills/mdm-data-publication/SKILL.md) | Platform modeling and governance guides; not blanket implementation of every warehouse methodology. |
| **1–2 · Data Engineer** — production | Python, SQL, configured reading, quality checks, reliable pipelines, Git and CI/CD. | [data-onboarding](skills/data-onboarding/SKILL.md), [data-quality](skills/data-quality/SKILL.md), [MDM Engineering, including refining rules](skills/mdm-engineering/SKILL.md#refining-rules), [sql-writer](skills/sql-writer/SKILL.md), [data-operations](skills/data-operations/SKILL.md), [pipeline-orchestration](skills/pipeline-orchestration/SKILL.md), [bookkeeping](skills/bookkeeping/SKILL.md), [change-journal](skills/change-journal/SKILL.md) | Operations also use [database-monitoring](skills/database-monitoring/SKILL.md), [production-support](skills/production-support/SKILL.md), [aws-snowflake-operations](skills/aws-snowflake-operations/SKILL.md), [access-audit](skills/access-audit/SKILL.md) and [openmetadata](skills/openmetadata/SKILL.md). No generic Spark or Airflow capability is implied. |
| **3 · Data Analyst** — discovery | Business questions, SQL, spreadsheets, exploratory visualization and storytelling. | [auto-ontology-product-query](skills/auto-ontology-product-query/SKILL.md) | Scoped questions over configured products; no general analyst workflow skill. |
| **3 · BI Developer** — production | Governed metrics, semantic models, dashboard refresh, access control and query performance. | [mdm-data-publication](skills/mdm-data-publication/SKILL.md), [semantic-views](skills/semantic-views/SKILL.md), [auto-ontology](skills/auto-ontology/SKILL.md), [aws-snowflake-operations](skills/aws-snowflake-operations/SKILL.md), [data-catalog](skills/data-catalog/SKILL.md), [openmetadata](skills/openmetadata/SKILL.md) | Scoped data exposure and semantic/query workflows; no generic dashboard builder or Power BI/Tableau administration skill. |
| **4 · Data Scientist** — discovery | Statistics, Python/R, feature engineering, experiments and predictive model evaluation. | [data-scientist](skills/data-scientist/SKILL.md) | General exploration and prediction guidance, not a production training service. Platform NER mention extraction belongs to Data Profiling; identity resolution belongs to approved modeling and matching rules. |
| **4 · AI / ML Engineer** — production | Model APIs, containers, CI/CD, model monitoring, LLM evaluation, RAG and agent deployment. | No end-to-end production AI/ML skill maintained here. | Semantic/query integration is adjacent support; it does not establish model serving, vector retrieval or agent deployment capability. |

Repository skills are operating guides, not a claim that a service is deployed
or a source is qualified. Captured files are Bronze; MDM owns identities, RDM
owns code sets and Silver holds source facts. Gold transformations, dashboards
and production AI are downstream responsibilities whose availability must be
verified separately. The [maintained lifecycle role map](skills/README.md#lifecycle-role-map)
is the detailed routing authority. Domain guides include
[security-master](arks/finance/skills/security-master/SKILL.md) and
[company-financials](arks/finance/skills/company-financials/SKILL.md);
[data-engineering-fundamentals](skills/data-engineering-fundamentals/SKILL.md)
provides conceptual learning.

## How the skills work

A **skill is a versioned operating guide for an agent**, with commands,
required evidence, outputs and approval gates. The agent follows the guide;
the CLI and workers execute the processing. Skills make the workflow repeatable
without giving an agent authority to approve its own findings or activate rules.

The repository provides **34 skills**: 32 core skills in [skills](skills) and 2 domain skills in the finance ark. The descriptions below
summarize when to use each guide; the linked skill owns its detailed procedure
and boundaries. `refining-rules` is the compatible entry point for the procedure
inside MDM Engineering.

### Discovery, configuration and MDM engineering

| Skill | Description |
| --- | --- |
| [data-platform](skills/data-platform/SKILL.md) | Starting point for data work: setup, connections, readiness and the route from captured evidence to verified operation. Coordinates specialist skills and their handoffs. |
| [data-profiling](skills/data-profiling/SKILL.md) | Reads captured deliveries and records structure, keys, relationships, time roles, code-set needs and quality findings. Produces a report and machine-readable findings; compares new deliveries with approved findings. |
| [data-modeling](skills/data-modeling/SKILL.md) | Turns approved profiling evidence into model decisions: data class, master entity type, identity versus lookup identifiers, relationships, hierarchies, grain and time. Defines approved Gold facts and dimensions when required. |
| [data-onboarding](skills/data-onboarding/SKILL.md) | Configures a new feed or domain from approved findings and model decisions: readers, Dataset Contracts, mappings, targets and steward metadata. Hands execution and proof to their owning skills. |
| [data-quality](skills/data-quality/SKILL.md) | Investigates defects and traces mastered data into downstream fields. Proposes and measures checks and fixes, then turns approved findings into configured input quality rules. |
| [mdm-engineering](skills/mdm-engineering/SKILL.md) | Owns MDM implementation and refinement: configuration-first changes, shared merge behavior, storage adapters, migrations and qualification. Adds engine code only for a demonstrated capability gap. |
| [MDM Engineering → refining-rules](skills/refining-rules/SKILL.md) | An MDM Engineering subworkflow for existing feeds: measure mapping, quality, matching and survivorship changes on pinned evidence, regenerate Mapping Documents and follow testing, approval and activation gates. |
| [sql-writer](skills/sql-writer/SKILL.md) | Renders portable table definitions, migrations and queries for the selected database using SQLAlchemy or SQLGlot. Keeps dialect differences out of copied business logic. |
| [adaptive-profiling](skills/adaptive-profiling/SKILL.md) | Chooses how deeply to profile a data set and when to stop, reporting each number as measured, sampled or estimated. Data profiling, data science and data engineering call it. |
| [testing](skills/testing/SKILL.md) | Chooses and writes the tests a change needs, starts watchers and copies files safely. |

### Execution, operations and access

| Skill | Description |
| --- | --- |
| [data-operations](skills/data-operations/SKILL.md) | Makes configured stores operational, applies approved schemas and Silver specifications, and runs loads. Owns delivery readiness, backlog, resource sizing, verification, recovery and the operational runbook. |
| [pipeline-orchestration](skills/pipeline-orchestration/SKILL.md) | Schedules and sequences qualified pipelines, with dependency, concurrency and start/stop controls on approved platforms. Leaves work execution and recovery semantics with Bookkeeping and Data Operations. |
| [bookkeeping](skills/bookkeeping/SKILL.md) | Controls declared work, frozen inputs, leases, checkpoints, retries and verified completion. Workers execute and verify their own work; Bookkeeping does not interpret source data. |
| [change-journal](skills/change-journal/SKILL.md) | Maintains durable event and receipt evidence, including processing identity used to recognize unchanged inputs. Guides initialization, migration, delivery inspection and producer-controlled recovery; does not schedule work. |
| [database-monitoring](skills/database-monitoring/SKILL.md) | Reads hosted PostgreSQL performance, locks, long transactions, costly statements and sanitized server logs. Reports bottlenecks through diagnostic logins without changing settings or stopping sessions. |
| [load-monitoring](skills/load-monitoring/SKILL.md) | Watches a running load and reports its progress and failures. |
| [performance-tuning](skills/performance-tuning/SKILL.md) | Estimates how long a load, build or query will take before it starts, and speeds up a slow one from measurements. |
| [production-support](skills/production-support/SKILL.md) | Produces bounded incident and efficiency diagnoses from run evidence, telemetry and logs, with architecture and security consultation. Recommends recovery or optimization without inventing a continuously running agent. |
| [aws-snowflake-operations](skills/aws-snowflake-operations/SKILL.md) | Guides this platform's AWS and Snowflake administration: target selection, Terraform, hosted stores, credit usage, ECR images and deployment procedures. Required before related infrastructure commands. |
| [access-audit](skills/access-audit/SKILL.md) | Independently assesses permissions and access controls using read-only evidence. Produces PASS/FAIL/NOT_TESTED findings and a coverage matrix; remediation belongs to the platform's operations owner. |

### Governance, catalogs and semantic consumption

| Skill | Description |
| --- | --- |
| [data-governance](skills/data-governance/SKILL.md) | Defines which evidence, processing steps and checks belong on a trusted source-to-output lineage path. Separates configured intent from completed, verified processing. |
| [data-catalog](skills/data-catalog/SKILL.md) | Organizes business domains, glossary terms, assets and lineage into understandable, configuration-derived descriptions. Keeps business meaning independent of the chosen catalog or visualization destination. |
| [openmetadata](skills/openmetadata/SKILL.md) | Publishes, repairs and reads back the platform's catalog in OpenMetadata. Owns destination-specific API mechanics; business definitions remain with Data Catalog and lineage policy with Data Governance. |
| [openmetadata-deploy](skills/openmetadata-deploy/SKILL.md) | Deploys the OpenMetadata server the catalog is published to. |
| [mdm-data-publication](skills/mdm-data-publication/SKILL.md) | Selects and verifies the exact governed MDM outputs for operational and analytical consumers. |
| [auto-ontology](skills/auto-ontology/SKILL.md) | Guides AutoOntology setup, reset and qualification as a read-only semantic consumer of permitted MDM, RDM and Silver tables. Preserves store authority, table-scope controls and existing inference permissions. |
| [auto-ontology-product-query](skills/auto-ontology-product-query/SKILL.md) | Builds and qualifies business-question workflows over configured data products in AutoOntology Chat/MCP. Checks product scope, definitions, joins, generated SQL, answers and unsupported-question behavior. |
| [semantic-views](skills/semantic-views/SKILL.md) | Builds the semantic views in AutoOntology, one per business domain: metrics, a worked query, and the keys and joins a data profile bears out. |

### Domain rules, progress reporting and learning

| Skill | Description |
| --- | --- |
| [security-master](arks/finance/skills/security-master/SKILL.md) | Defines the Security domain's source evidence, keys, identifiers, listings, matching, survivorship and run order. Consult before changing Security contracts, rules or loads. |
| [company-financials](arks/finance/skills/company-financials/SKILL.md) | Defines reported financial figures, fiscal-year identity, year-end changes, standard line items and fundamental measures. Consult before changing financial mappings, calculations or interpretation. |
| [data-engineering-fundamentals](skills/data-engineering-fundamentals/SKILL.md) | Teaches pipeline, ETL, storage, SQL, batch/streaming, scheduling and parallel/cloud computing concepts. A learning guide for understanding data engineering rather than an operational runbook. |
| [data-scientist](skills/data-scientist/SKILL.md) | Guides dataset preparation, exploration, visualization, experimentation and prediction, including A/B tests, forecasting and clustering. General analysis guidance rather than a production ML deployment workflow. |
| [agent-progress](skills/agent-progress/SKILL.md) | Reports verified milestones and results in the conversation for any workflow. |
| [agent-progress-visuals](skills/agent-progress-visuals/SKILL.md) | Designs clear, accessible visual feedback for AI-agent activity. |

In practice, a new feed follows **profile → model → map and check → test →
approve → activate → run and verify**. The Mapping Document is a generated
spreadsheet that stewards can review and propose changes to. Those changes
become executable only through a reviewed, tested and approved Rules version.
If configuration cannot express a required operation, a separately reviewed
Python custom step can be added and qualified.

## Onboard a brand new data source

The goal is to turn a captured delivery into **understood records, reviewed
rules and a verified result**. Start with
[data-platform](skills/data-platform/SKILL.md), then follow
[data-onboarding](skills/data-onboarding/SKILL.md) for the detailed procedure.
Use [refining-rules](skills/refining-rules/SKILL.md) when the feed already has
a contract and you are changing it. A second master entity type from the same files
gets its own onboarding and source folder.

1. **Prepare the working environment and source evidence.** Follow the
   [setup guide](skills/data-platform/SKILL.md#0-setup), choose the captured
   files and retain their receipts and hashes. Research what the repository
   already knows about the provider, identifiers and delivery format. Get
   permission before making a new provider request, including for documentation.
   Run `bezalel doctor`; credentials stay in the environment.
2. **Profile the whole delivery and agree what its parts mean.** Identify
   record boundaries, keys, links, dates, sensitive fields and quality defects.
   Reuse approved findings for unchanged inputs. The operator approves the
   findings before mapping decisions proceed. Plan the parts in dependency
   order: master data first, then required reference data, then transaction
   tables and separate relationships in silver. Metadata parts go to Bookkeeping.
3. **Name the feed and define its contracts.** Create
   `arks/<ark>/sources/<source>/source.yaml`. Declare how to read the capture and
   how each record type maps to a master entity type: record key, identity identifiers,
   cross-references, fields, relationships and source time. State whether
   the delivery is full or incremental; absence from a later file does not by
   itself retire an identity or close a relationship.
4. **Define quality and mastering decisions.** Add the measured checks and
   fixes in `quality.yaml`. Reuse the destination entity type's matching and field
   priorities; adding the feed to them is a merge-policy change requiring review.
   A new entity type also needs its own supported model and merge rules. Declare the
   worker steps and verify that every required profile exists. If configuration
   cannot express an operation, record the gap for separate engineering work.
5. **Make the rules readable to stewards.** Generate the source's Mapping
   Document, and the entity type's workbook when its rules changed. Reconcile steward
   feedback with the YAML and regenerate the workbook. Preview the Data Catalog
   from the files. From a checkout, first run `bezalel ark assemble`, which
   builds the install from the core and every ark. The commands below use an
   invented source name that you replace with your real folder name:

   ```bash
   bezalel ark assemble
   bezalel rules mapdoc write --only example.register
   bezalel rules mapdoc check
   bezalel rules catalog plan
   ```

   For an installed bundle, the writable folder set in `BEZALEL_RULES_ROOT` is
   the rules root. These commands generate or inspect metadata; they do not
   approve or activate processing. Add the approved profiling summary as
   `profile.yaml` when publishing the part's silver and reference-data metadata.
6. **Check and load.** The files of the install are the rules: `rules check` accepts them offline, and
   `bezalel load` registers them in MDM, then prepares, submits and drives each bundle of a capture.
   Load into a disposable store first and read the counts
   ([check and load](skills/data-onboarding/LOAD.md)). Nothing is saved, approved or activated before a run.
7. **Run, verify and expose the result.** Use the declared
   [Bookkeeping workflow](skills/bookkeeping/RUN.md). Workers do the work
   and check their own results. Check that all units are
   verified and the run is finalized. Register and land silver explicitly where
   needed. After the metadata PR is merged, publish the reviewed catalog plan
   to the configured catalog server; publication is a separate action.

Keep findings, decisions and evidence in
`.scratch/onboarding/<source>/onboarding-log.md`. Public documentation contains
counts and invented examples; actual records and credentials stay private.
The detailed [contract reference](skills/data-onboarding/REFERENCE.md) is the
authority for syntax and protected identity fields.

## Rules: an easy guide

Start with the [engine rules primer](docs/engine-rules-primer.md) for supported
functions and examples, grouped into reading, values, text, conditions, lookups,
aggregation, MDM mapping, quality, matching, field selection, relationships and
workflow control.

**Rules are the agreed instructions for interpreting and mastering data.**
They answer different questions; one rule should not silently answer another.

| Question | Where the answer lives | In plain words |
| --- | --- | --- |
| How do we read this file? | The source's `read:` block or accompanying reading YAML | Locate records and extract typed fields from the captured format. |
| What does a row mean? | Dataset Contracts under `dataset_contracts:` in `source.yaml` | Name its entity type, record key, identifiers, fields, links and time. |
| Is a value usable? | `quality.yaml` | Apply declared fixes, check the result and report what was set aside or withheld. |
| Do records describe the same subject? | The source's `merge.yaml` (its matching rules), under the entity type in `arks/<ark>/rules/merge/entity_types/<kind>.yaml` | Approved matching rules use identity evidence; lookup references alone do not join records. |
| Which source supplies a field? | Each source's `rank` in its `merge.yaml` (the lower wins), which the install's `ranking.yaml` may override | Rank eligible source values after identity has been resolved. |
| Is an identifier well formed, and may it decide identity? | `arks/<ark>/rules/identifiers/` and the entity type's Identifier Contracts | Format validation and identity authority are separate requirements. |
| What do codes and links mean? | `arks/<ark>/rules/reference/`, pinned reference versions, including the relationship types (RDM code set `mdm-relationship-types`) | Give values and relationship types a shared, explicit meaning. |
| What runs, and when is it complete? | The source's `bookkeeping` section or `arks/<ark>/rules/pipelines/<pipeline>/pipeline.yaml` | Declare worker steps, dependencies, checks and completion requirements. |

### Example: choose a field winner without changing identity

This is an **illustrative fragment**, with invented source codes, from a Company
merge policy. It is not a complete contract or an approval to use those sources.

```yaml
defaults:
  sources:
    - example.register.company.v1
    - example.partner.company.v1
fields:
  address:
    sources:
      - example.partner.company.v1
      - example.register.company.v1
```

After approved matching establishes the identity, the register is preferred
for eligible fields in general; the partner is preferred for the address.
The lower-ranked source can supply an eligible value when the preferred one
has none. Freshness, authorized clearing and other policy conditions still
apply. This priority list does not make two records the same Company.

Quality rules also have distinct outcomes: **`flag`** records a failed check;
**`withhold`** keeps the value but excludes it from matching; **`exception`**
sets the record aside for review instead of merging it. Fixes run before checks
and retain the original value in their evidence. Batch continuation follows the
contract's declared reasons; a rejected record must remain visible in the report.

### Change rules safely

- **Keep identity stable.** Changing a record key, publication key or set of
  identity identifiers requires a new source code. An ordinary mapping or
  quality change needs a new tested version; adding a lookup reference does
  not itself change identity.
- **Measure the effect.** Show which fields, matches, deferrals and winners
  change on pinned captures. A source-order change can alter existing winners;
  a matching-rule change can alter which records share an identity.
- **Keep the written views equal.** Regenerate affected Mapping Documents
  when their rules or generator change. `rules mapdoc check` compares all
  committed workbooks with current rules. The catalog is another published view
  of those files, not a separate place to edit processing behavior.
- **Review before use.** Test the exact version, obtain operator approval,
  and activate only when instructed. Follow
  [refining-rules](skills/refining-rules/SKILL.md) for changes to an existing feed.

For a concrete example, read the
[Company source contract](arks/finance/sources/sec.company/source.yaml),
its [quality rules](arks/finance/sources/sec.company/quality.yaml) and
the [Company merge policy](arks/finance/rules/merge/entity_types/company.yaml) together. The
[contract reference](skills/data-onboarding/REFERENCE.md) explains the full language.

## Implementing and operating MDM

Master Data Management unites **people, process and technology** around shared
enterprise subjects. Governance establishes what may be trusted; modelers
define identity and relationships; engineers automate integration; stewards
resolve exceptions. [MDM Engineering](skills/mdm-engineering/SKILL.md) contains
the [refining-rules procedure](skills/mdm-engineering/REFINING-RULES.md) for an
existing feed's mapping, quality, matching and survivorship changes. Add engine
code only when the accepted requirement exposes a capability configuration
cannot express.

### Seven implementation steps

| Step | What the organization establishes | Repository route and boundary |
| --- | --- | --- |
| **1. Governance policies and standards** | Business definitions, ethical and permitted use, access permissions, quality requirements and decision authority. | [Data Governance](skills/data-governance/SKILL.md) and [Data Catalog](skills/data-catalog/SKILL.md); record agreed controls and owners before activation. |
| **2. Domains and physical models** | Master subjects, fields, identity, relationships, grain and time; durable structures that enforce the accepted model. | Profile captured evidence, then use [Data Modeling](skills/data-modeling/SKILL.md). Configure the shared MDM model; schema changes require a demonstrated gap. |
| **3. Integration** | Repeatable capture, provenance and source-to-model mappings. | [Data Onboarding](skills/data-onboarding/SKILL.md) configures a new feed; [Data Operations](skills/data-operations/SKILL.md) runs it. Source APIs require separate acquisition permission; processing reads retained captures. |
| **4. Profiling, quality and matching** | Measure source defects, enforce approved input checks and resolve identity under matching policy. | [Data Profiling](skills/data-profiling/SKILL.md) informs design before loading; [Data Quality](skills/data-quality/SKILL.md) and MDM Engineering's refinement workflow govern changes. Name variation alone never establishes identity. |
| **5. Stewardship** | Review ambiguous or conflicting cases with accountable human decisions. | Hold unsafe identity effects while retaining source/review evidence. Supported stewardship commands record actor and reason. New records follow the entity type's creation rule rather than universally requiring manual approval. |
| **6. Hierarchies and relationships** | Typed endpoints, parent/child constraints, cardinality and valid dates. | Model the meaning before activation; configure supported relationship rules and qualify any missing shared primitive through MDM Engineering. |
| **7. Publication** | Choose operational or analytical consumers and verify what each receives. | Consumers read committed MDM state and provenance. Source-system write-back APIs and downstream BI integration require their own implemented, qualified delivery path. |

These are coordinated workstreams, not permission to postpone profiling or
relationship design until after loading. The detailed
[MDM lifecycle guide](skills/mdm-engineering/MDM-LIFECYCLE.md) supplies handoffs
and completion criteria.

### Master data, transactions and multiple domains

Master data describes **subjects with identity and lifecycle**; transaction
data describes **events about them**. Example domains include customers,
products, locations, suppliers/partners, assets and industry-specific subjects.
A purchase, procedure performed or insurance claim is an event; a patient or
piece of equipment may be a master subject. A price's classification depends
on its grain and time model. A slowly changing value alone is not proof of
master data.

Multi-domain MDM manages several accepted entity types through one engine, each with
its own identity contract and governed relationships. A customer contract or
invoice can involve several domains without collapsing them into one identity.
These examples do not claim that this repository configures every such domain.

Reference data supplies shared meanings through code sets, classifications,
units and geographic codes. Although some MDM descriptions group it under the
master-data umbrella, this platform keeps **RDM separate from MDM**: authorized
owners publish approved code-set versions, and consumers pin the version they
use. Code hierarchies belong to RDM; relationships among master entities belong
to MDM. Reference changes retain approval, access controls and version history.

### Who does the work

| Responsibility | Accountable role | Skill support |
| --- | --- | --- |
| Policies, definitions, quality requirements and permitted access | Governance leaders and policy specialists | Data Governance, Data Catalog and Access Audit |
| Domain identity, schema, relationships and hierarchy meaning | Data modelers and architects | Data Profiling, Data Modeling and MDM Engineering for shared storage gaps |
| Ambiguous identities, corrections and attributable resolutions | Data stewards | Reviewed Mapping Documents, MDM review evidence and supported stewardship commands |
| Source contracts, integration, runtime and consumer verification | Integration engineers and API developers | Data Onboarding, MDM Engineering → refining rules, Data Operations and Bookkeeping |

### From source records to a golden record or linked view

1. **Ingest retained evidence:** preserve source keys, versions and provenance.
2. **Map and align:** map each record to the accepted central model through its
   Dataset Contract, keeping identifiers distinct from lookup references.
3. **Check and standardize:** apply approved input quality rules and versioned
   reference meanings, retaining the original source evidence.
4. **Match:** resolve identity using the entity type's approved Identifier Contracts
   and matching rules. Similar names are evidence to investigate, not an
   instruction to merge.
5. **Review exceptions:** route unresolved/conflicting identity effects to
   stewardship; keep accepted automatic creation and joins policy-driven.
6. **Consolidate and explain:** the Merge Stage commits affected identities,
   bindings, per-field winning values, history and reviews atomically. Linking
   a source record, consolidating two existing masters and selecting field
   values are separate decisions.
7. **Publish and verify:** expose committed changes to authorized readers and
   verify the destination. An **operational** pattern uses authoritative golden
   records in business systems; an **analytical** pattern exposes a linked
   360-degree view for reporting while preserving source contributions. These
   consumption patterns can coexist. Neither implies an implemented generic
   outbound API or permission to overwrite a source system.

## How mastering works

**Mastering turns different source descriptions into one stable identity with
explainable fields and relationships.** Reading a file, joining tables and
mastering an identity are different operations.

![Mastering: evidence, identity decisions, field selection and verified read-back](docs/diagrams/mastering-flow.svg)

[PNG](docs/diagrams/mastering-flow.png) ·
[Mermaid source](docs/diagrams/mastering-flow.mmd) ·
[Editable Excalidraw](docs/diagrams/mastering-flow.excalidraw)

### Identity, fields and relationships are separate decisions

| Decision | Meaning | Example, using invented data |
| --- | --- | --- |
| **Source Record Binding** | Assign a source record to the identity it describes. | Two providers report the same approved legal-entity identifier, so their records can bind to one Company under its Identifier Contract. |
| **Identity Consolidation** | Decide that two existing master identities represent the same subject. | A correction proposes combining two published Companies. This needs its own accepted decision; it is not implied by a field priority. |
| **Field Survivorship** | Select an eligible value after identity is resolved. | One source supplies the preferred legal name; another supplies an address where the policy allows it. Values that lose remain evidence. |
| **Relationship projection** | Create a typed link between accepted endpoints for the stated time. | A Company is an accounting subsidiary of another Company. This is different from a reported holding or beneficial ownership. |

For example, suppose two captured sources call a fictitious business “Example
Company A” and “Example Co. A”. An approved shared identifier can establish
that both records describe one Company. A separate field rule then chooses
its displayed name and address. The result retains one master ID, the source
records and why each value won. Without sufficient identity evidence, the
records remain separate even if their names look alike.

An Identifier Contract states which identifiers may decide identity and the
cardinality they must obey. **Every identifier is mastered:** an identifier with no matching rule is recorded on the golden record, and sharing one
does not join records. A name rule can bind only with measured evidence and
approval of that exact rule. Similar names alone are not a general merge rule.
Ambiguous records stay unbound or go to a steward for review.

### What happens in a batch

1. **Prepare source evidence.** `mdm.prepare` maps a source extract through its
   Dataset Contract. Source Stage keeps the newest reading of each source
   record; bronze retains the earlier captured evidence.
2. **Propose identity decisions.** Approved identifier rules run first;
   approved name rules follow where applicable. The proposal names the
   evidence and pinned policy it relies on.
3. **Merge.** `mastering.merge` takes the prepared records one file at a
   time under the entity type's database lock (shared, so merges of one entity type run beside
   each other; a part falls back to the exclusive lock only when contended),
   finds or creates each master, and commits the file with its masters,
   identifiers and reviews. A large batch is cut into parts, each its own file
   and transaction. A retry skips a file already committed, and the Change
   Journal records each merged batch.
4. **Check and read what changed.** The worker's check reads the committed rows
   back and compares them with the receipt. A reader pulls the masters changed
   after its own checkpoint. Nothing is pushed or stored for delivery.

The Merge Stage is the only writer of master state. It recomputes the affected
identities and the links requiring revalidation, rather than loading every
record in a connected network. Each file commits in one transaction, so a retry
skips what is already committed and never applies a file's effect twice. The
Change Journal records each merged batch, and the worker's check reads the
committed rows back before Bookkeeping completes the unit.

### The model today

The repository has configured merge rules for **Company, Person, Security and
Fund Structure**. N-PORT adds Company registrants, Security contracts and Fund
Structure series alongside the existing submissions, GLEIF, ADV, ownership and
13F definitions. Adviser and Audit Firm are profiles on Company; a Fund profile
can attach to Company or Fund Structure, according to the subject's model.
Each source still needs its own verified run and activation record.

Branch, Government Entity, International Organization and Market/Venue are
other supported domain boundaries; their presence in the model does not mean
every domain has an active source. A subsidiary and its adviser
remain separate Companies. A rename of the same identity retains its stable
master ID and historical names. Consolidation retains aliases and decisions;
replay needs the accepted identity registry and decision history as well as
source evidence.

## How the Data Catalog is built

The **Data Catalog is the searchable description of the platform's data**.
It helps a business reader ask “What does this field mean and where does it
come from?” and an architect ask “Which contract, source and rule produce it?”
The catalog server is **OpenMetadata**. Metadata is published **one way from
the rules files** into the platform's `edgartools-rules` service.

![Data Catalog: approved profile summaries and source/mastering rules publish one way into OpenMetadata](docs/diagrams/data-catalog-flow.svg)

[PNG](docs/diagrams/data-catalog-flow.png) ·
[Mermaid source](docs/diagrams/data-catalog-flow.mmd) ·
[Editable Excalidraw](docs/diagrams/data-catalog-flow.excalidraw)

| Catalog area | What a reader can discover | Metadata input |
| --- | --- | --- |
| **Sources and datasets** | Feeds, record meaning, source paths, identifier use, mappings and critical data elements. | `source.yaml` and its Dataset Contracts. |
| **Master fields** | Master entity types, their fields, the datasets that fill each field in priority order, and column-level source-to-master lineage. | Source mappings, `arks/<ark>/rules/merge/entity_types/*.yaml` and each source's `merge.yaml`. |
| **Silver** | A table specification per profiled part, every field's logical type, nullability and sensitivity, and the quality rules it needs with failed-row counts from that profiled delivery. | Approved profiling findings summarized in `profile.yaml`. |
| **Reference data** | Code sets the profiled data needs, whether existing or proposed, and lineage to the silver tables that use them. | Code-set metadata in the same approved profile summary. |

### From profiling to discoverable metadata

1. Profiling writes a report and `findings.yaml`. It lists checks even when
   the profiled data passes them, reference code-set needs and silver fields
   for every part, including master-data parts.
2. After approval, profiling's `catalog` mode produces
   `arks/<ark>/sources/<source>/profile.yaml`. This public summary carries schema
   names, types, classifications and counts; samples and actual source values
   stay outside the public repository.
3. Onboarding or refinement generates the Mapping Document and reconciles
   the reviewed mappings and policies with their Rules files.
4. `bezalel rules catalog plan` builds the proposed catalog from
   those files without contacting the catalog server. An explicit
   `rules catalog publish` reconciles the platform's OpenMetadata service
   with the plan, including removal of entries the files no longer name.

**What this proves:** the catalog describes the supplied contracts and profile
summaries. It can include draft source contracts and proposed code sets; a
catalog entry is not proof of activation, a physical table load or a current
passing quality check. Silver and RDM profile entries appear only when their
approved summaries are supplied. Cataloged quality requirements do not create
silver enforcement: the current `quality.yaml` execution path checks MDM input
records, and silver has no corresponding generic quality worker yet.

Changing the catalog does not change processing rules. For a specific live
record, use **`bezalel context`**: it reads master fields and winning
sources, relationship periods, reference meanings or silver table descriptions
from the appropriate store. The catalog answers what data is described;
context answers what the stores currently hold, with provenance and time.
See the [catalog implementation](bezalel/rules/catalog.py),
[profiling findings contract](docs/specs/profiling/findings.md) and
[agent-context specification](docs/specs/agent-context/spec.md).

### Where OpenMetadata and AutoOntology sit

Two catalogs sit beside the stores, each with its own deployment and its own storage. Neither writes to a
platform store.

![OpenMetadata and AutoOntology: where each gets its data and keeps its state](docs/diagrams/catalog-placement/catalog-placement.svg)

[Interactive HTML](docs/diagrams/catalog-placement/catalog-placement.html) ·
[Diagram source and regeneration](docs/diagrams/catalog-placement/README.md)

- **OpenMetadata holds metadata.** `rules catalog publish` writes it from the repository rules; the server never
  reads the stores. Its metadata lives in its own database and search index.
- **AutoOntology reads data.** It imports MDM, RDM and Silver only, table by table from the exposure list, through a
  SELECT-only reader login. It never reads Rules, Bookkeeping, Change Journal, captures, Gold or OpenMetadata.
  Its ontology and vectors live in its own storage, and its concepts stay proposals until reviewed.
- **No sync between them.** An approved definition goes into the rules first, then is published. See the
  [openmetadata](skills/openmetadata/SKILL.md) and [auto-ontology](skills/auto-ontology/SKILL.md) skills.

## Getting started

For local development, use
[Shared PostgreSQL initialization](docs/local-agent-testing.md). Agents share
one server containing MDM, RDM, Rules, Bookkeeping, the Change Journal and
silver. Initialization provisions worker access; `--no-silver` leaves silver
out. Separate data copies are for disruptive tests or recovery;
reinitialization preserves existing data.

Before loading retained captures, follow the
[initial and daily source-load sequence](docs/initial-and-daily-source-load.md).
It separates complete source coverage from Change Journal selection and lists
the remaining source-registration and mastering gaps.

Start with the [data-platform setup guide](skills/data-platform/SKILL.md#0-setup)
for the packaged `bezalel-data` CLI, Rust engine, skills and pinned rules.
Python 3.12+, Rust tooling and the appropriate PostgreSQL stores are needed.
Credentials and database addresses are supplied through the environment,
outside Git and chat. The [aws-snowflake-operations](skills/aws-snowflake-operations/SKILL.md) skill
holds the infrastructure install steps; applying them is an operator action.

Once installed, these commands let you inspect the interface and metadata plan:

```bash
bezalel --help
bezalel doctor
bezalel ark assemble
bezalel rules catalog plan
bezalel workers describe mdm.prepare
bezalel workers describe mastering.merge
```

Run a feed using [Bookkeeping run mode](skills/bookkeeping/RUN.md); resume one
using its [recovery guide](skills/bookkeeping/RECOVERY.md). Check that every
declared worker profile exists before submitting a pipeline. A bounded worker
invocation does not prove the complete run finished: completion requires every
declared unit to be verified and the run finalized.

### Current integration boundaries

| Area | Implementation and remaining boundary |
| --- | --- |
| **Configured source reading** | Rust behind the Python `SourceEngine` facade. XML, JSON, JSON Lines, CSV and Parquet, supported archive/envelope forms, and declared streaming paths; see [READING](skills/data-platform/READING.md). Unsupported formats need a qualified Python custom step. |
| **Current source definitions** | The [source inventory](#sources-in-the-repository) lists the finance ark's 23 sources. Qualification differs by feed; a definition is not activation evidence. |
| **Live capture** | `provider.capture` has offline HTTPS JSON qualification. Company still selects `artifact.copy`; live acquisition and continuation integration are separate work. See [configured capture](docs/configured-capture.md). |
| **Silver landing** | Silver workers land rows and derive tables as a load's steps; `deploy-silver.sh` registers every committed table spec on a store and prints each as created, recorded or unchanged. |
| **AWS execution** | A hosted load runs on AWS Step Functions with one Fargate task ([hosted loads](skills/data-operations/HOSTED-LOADS.md#where-a-load-runs)); it is not scheduled. The image build publishes to ECR itself. |

Terraform separates passive infrastructure from access control. Administrators
provision infrastructure; application rollout uses the deployer principal;
runtime uses service-assumed roles. Passive roots do not create runnable
workloads, schedules, image rollouts or runtime secret values; the one workload
root is the [load machine](infra/terraform/README.md#the-load-machine). The one image is built and published by the Loader image workflow
(["Image management"](skills/aws-snowflake-operations/SKILL.md#image-management)).

## Repository guide

| Location | Purpose |
| --- | --- |
| [CONTEXT.md](CONTEXT.md) | Business vocabulary, identity and relationship meanings. |
| [skills](skills) | Versioned agent workflows and operating guides. |
| [rules](rules) | The core's rules: shared lists and settings that name no domain. |
| [arks](arks) | Domain arks; [arks/finance](arks/finance) holds the finance sources, entity types, rules, code sets and Gold objects. |
| [Runtime responsibility map](docs/architecture/runtime-responsibilities.md) | Current Rust/Python/database ownership and migration prerequisites. |
| [Combining and reducing extracts](skills/data-platform/COMBINING.md) | Configured joins, collections and complete-set reduction. |
| [crates/source-contract](crates/source-contract) | Generic Rust engine, reached through Python callers. |
| [bezalel/workers](bezalel/workers) | External workers, each with the check of its own result. |
| [MDM specifications](docs/specs/mdm/README.md) | Identity, evidence, merge, publication and recovery contracts. |
| [RDM specification](docs/specs/rdm/spec.md) | Code sets, approved versions, hierarchies and crosswalks. |
| [bezalel/silver_writer](bezalel/silver_writer) | Silver landing, derived tables and MDM-ID links. |
| [packages](packages) | Separately owned data bundle, Bookkeeping and Change Journal distributions. |
| [infra/terraform](infra/terraform) | AWS infrastructure and access roots. |
| [infra/snowflake](infra/snowflake) | The hosted MDM store on Snowflake Postgres and the managed mirror. |
| [tests](tests) | Unit, architecture, MDM, engine and PostgreSQL acceptance evidence. |

Before contributing, read [AGENTS.md](AGENTS.md). Use a dedicated runtime branch
and worktree, run the checks affected by the change, and open a PR.
