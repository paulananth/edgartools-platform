---
name: data-catalog
description: Define business domains, glossary projections, asset meaning and publication evidence for a replaceable catalog, semantic layer or renderer. Use for catalog semantics, portability or missing metadata coverage; the destination skill owns native publication and readback.
---

# Data catalog

Data Catalog owns the publication contract: the approved domains, glossary
terms, assets and associations a steward should see, with stable logical
identities and criteria for confirmation. Carry the same meaning to every
catalog or renderer.

## Shared rules

Follow [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops)
for approval, activation, provider requests and private connections, and
[Data Onboarding's hard stops](../data-onboarding/SKILL.md#hard-stops) for
configuration-only work and public evidence. Use approved configuration and
retained evidence. The publication contract grants no permission: a plan,
proof, merge or readback does not authorize publication, reset, deployment,
source processing or switch-on.

## Start here: prepare a publication handoff

Use for new or changed catalog metadata, or to check existing coverage.
Take the approved model and vocabulary, selected checked Rules folder,
governed path and gaps, and configured quality definitions. Set the source,
target and destination scope. Route missing inputs to their
[owners](#decisions-artifacts-and-handoffs); leave unsupported claims open.
If the source log covers this scope, [resume the publication](#resume-a-publication)
before planning again.

1. **Specify the expected inventory.** Name logical assets, business meanings,
   associations and required evidence from those inputs. Open [MODEL.md](references/MODEL.md)
   for a semantic decision or [the source trace](#trace-a-source-and-domain-through-the-pipeline)
   for an unresolved path. For a relationship fact, use
   [the fact-evidence gate](#confirm-relationships-before-showing-them).
2. **Check the configured projection.** For OpenMetadata, run
   `bezalel rules catalog plan --root <rules-folder>`. Exit zero returns the
   whole selected Rules root as JSON and reports `PENDING` on stderr; nothing
   was sent. Compare only the scoped domains, assets, quality definitions and
   lineage with the expected inventory. Report a refusal or missing mapping
   to its owner; neither is a completed publication.
3. **Hand off and reconcile.** Give the logical inventory, configuration and
   destination versions, scope and known gaps to [the destination owner](#choose-the-catalogs-own-skill).
   Reuse matching proof or use [connected qualification](#qualify-one-connected-example-first)
   for new scope. Stop before any write without its own authorization or any
   claim without [matching evidence](#report-publication-as-separate-outcomes).

## Keep business meaning and storage separate

Three different facts, kept as different tags:

- A subject domain says what the data is about.
- A processing layer says which plan database holds it.
- A certification says how finished that store is. Gold certifies the master
  and reference stores. Silver certifies the prepared store. A captured source
  dataset stays uncertified. The rules' sign-off of one dataset is a
  fourth fact, **Certified** (`CONTEXT.md`): a separate tag, never the
  certification field. Gold is not a layer and not a
  subject. How a destination stores that certification is in the
  [openmetadata](../openmetadata/SKILL.md) skill.

A proposed table in the prepared store is still Silver certified and still has
no data class. Do not invent a class, a domain, or a certification the data
model does not name.

A relationship type is vocabulary. Read its versioned RDM authority and
attribute locations in
[data-modeling](../data-modeling/SKILL.md#what-the-platform-already-says).
Its permitted ends are not evidence that a relationship exists. A dataset
that declares a type is not lineage to that type. The
[openmetadata](../openmetadata/SKILL.md) skill owns its destination mapping.
The governance picture of a target is the
[data-governance lineage skill](../data-governance/LINEAGE.md).

### Confirm relationships before showing them

Show only real, confirmed relationship facts, never possible relationships.
Their evidence may be mastered links in MDM, retained source assertions, or
landed transaction references in Silver. For a fact projection, check each
relevant layer in the selected environment against its installed storage
contract. An empty MDM relationship table does not
prove that source-reported associations or transaction connections are absent.

For a mastered link, verify retained endpoint masters, exact type and direction,
committed provenance and applicable business dates. For a source-reported
association, validate the immutable reading, its current source binding and
the referenced master's resolution through the normal lookup. Label it as
reported by the source; do not promote it to an active mastered link or invent
a start date. For a transaction connection, verify the landed row's references,
source evidence and reporting period; keep it transaction data. A configured
table is not a landed row. Retired, rejected, waiting or unresolved candidates
are not confirmed mastered links. Label historical facts with their period.

A type's allowed endpoint entity types, a source mapping, a definition mention or an
implemented worker is not confirmation. Do not expand permitted entity types into
every possible pair. Keep definitions separately as vocabulary, without
drawing them as real links on domain or glossary relationship graphs.

For a fact projection, report counts, evidence time, layer and scope. Zero
verified facts means show none; an unavailable or incomplete layer means
unknown, not zero. Omit affected fact edges when evidence is unknown, not the
vocabulary, domains, datasets, glossary annotations or genuine dataset/pipeline
lineage. Keep record values and private evidence references out of public
artifacts.

The configuration-only plan and publish path (the destination's commands: for OpenMetadata,
[openmetadata](../openmetadata/SKILL.md)) publishes vocabulary
and metadata lineage, not relationship facts: it emits no domain-to-type or
identity-to-type fact edges from permitted endpoints. It does not read live
relationship evidence or prove that facts are absent. Publish that metadata
without a live-fact prerequisite; any separate fact projection must compare
each proposed edge with the evidence above. The destination skill owns scoped,
authorized cleanup and native readback. Readback confirms metadata storage,
not business truth.

## Understand the model before publishing

Read [MODEL.md](references/MODEL.md) when organizing domains, layers, glossaries,
products, quality or lineage. These are different dimensions, not interchangeable
folders. Browse by business domain first; processing layer is a separate filter.

1. Discover the selected configuration, declared entity types, dataset grain,
   field definitions, transformations, checks, matching rules and dependencies.
   Each configured entity type is a business domain, not each individual record.
   Reuse the same method for every source and entity type; no entity/provider lists or
   rename dictionaries. Preserve the distinction between defined and qualified.
   Read the settled domain type in the
   [openmetadata](../openmetadata/SKILL.md) skill before asking the operator
   to choose a type again.
2. Identify the business subject, vocabulary, processing layer, physical location
   and responsible people independently. Use evidence-backed definitions and
   understandable display names. Persist reviewed meaning in its owning
   configuration. Propose uncertain meanings for review; do not invent them.
   Project the glossary as this skill describes. The OpenMetadata write is the
   [openmetadata](../openmetadata/SKILL.md) skill. Create a data product
   only when [MODEL.md](references/MODEL.md) says a product definition exists,
   and declare it beside the sources that fill it, in `sources/catalog-products.yaml`
   (a domain's master and its datasets, or the tables it names), with the words a
   technical name is shown with; the publisher names no table and no source.
   Missing definitions go to profiling or onboarding; changes to existing
   definitions go through refining-rules.
   A description is written where the catalog would otherwise say nothing: measure the plan for descriptions of under
   25 characters, take the words from the rules file that owns the thing (an identifier's `description`, a column's
   `definition`), and name each gap no rules file words rather than invent one.
   **Every field of a master entity type has a definition** in `sources/catalog-fields.yaml` (an ark adds its part,
   `catalog-fields.<ark>.yaml`): `kinds: {<kind>: {<field>: <words>}}`. It is catalog-only, read by no merge rule, so
   writing it changes no rules version and reloads nothing. The words say what the field is in the source's or standard's
   own term (the path it reads, the standard's code list), never how the merge fills it; the catalog adds that. Write
   them from the source's field map and the provider's published terms, and say "such as" for a code list you have not
   read. A definition for a field the entity type does not have is refused. A new field is not finished until it has its words
   and a quality decision ([data-quality](../data-quality/SKILL.md)): a check measured on the delivery, or a plain
   statement that none was found.
3. Select the destinations and versions. Read only the applicable adapter
   reference: the [openmetadata](../openmetadata/SKILL.md) skill for
   OpenMetadata; [PORTABILITY.md](references/PORTABILITY.md) for another
   catalog or renderer.
   State each capability as tested, documented-only or unsupported.
4. Map logical objects and relationships to native objects explicitly. Preserve
   ownership, review state, term associations, transformation meaning and quality
   failure actions. A native identifier belongs in the destination mapping,
   not in business identity. Unmapped meaning is a visible gap, not success.

### Find source inventories at the right level

Distinguish configured source scopes from top-level source groups. A configured
scope is a `sources/<folder>/source.yaml` and its `source:` identifier;
the catalog may show each scope as a schema. That inventory is not automatically
the top-level source list. When asked for top-level sources, use the explicit
source hierarchy or operator-approved grouping. Do not infer groups by splitting
identifiers on dots, matching provider display names, or reading catalog schema
names as roots. If no grouping is recorded, ask before reporting a top-level
count. List pipelines separately: some belong to a source group, and others are
standalone. Claude asks for a missing grouping through the built-in AskUserQuestion tool.

### What a provider says about a source

A source's provider, authoritative page, cadence and access rules are shown on the source's pipeline service and its
pipelines, read from the source folder's provider file (`sources/providers.yaml`), which copies settled facts from the
ark's rows of the [data-operations](../data-operations/PROVIDERS.md) provider registry. Edit the row and the entry together:
nothing compares them. A fact the registry marks unverified is never written to the catalog.

### Trace a source and domain through the pipeline

When asked how a source supplies a domain, trace the configured path end to
end. A domain tag or a source name alone does not establish a pipeline, and the
relationship is not necessarily one-to-one: one source can supply several
domains, and one domain can receive data from several sources.

1. Resolve the source to its exact `sources/<folder>/source.yaml` and
   `source:` identifier. Read its `dataset_contracts` to find the datasets and
   declared entity types it supplies. Follow those entity types to
   `rules/merge/entity_types/<kind>.yaml`, the source's own `merge.yaml` and the
   applicable merge policy. Do not
   infer the source from a domain label or split a dotted identifier.
2. Trace execution from that source document's `bookkeeping.targets` and
   ordered `steps`: record each operation, prerequisite, input and output
   asset. Follow `rules/source-sequence.yaml` for the inventory target and
   preferred source order only. Its `after` entries are not Bookkeeping step
   dependencies and do not cause another source to run. An optional
   `catalog.pipelines.<target>.display_name` sets the catalog label while
   preserving the Bookkeeping target and its downstream references.
3. Trace reference data independently. Follow code sets declared by the
   source findings/contracts to their RDM definitions and catalog assets;
   identify which configured steps consume them. RDM is a distinct reference
   store, not an assumed stage in every source's Bookkeeping target.
4. Trace prepared outputs from each `sources/<source>/silver-*.yaml`
   specification to its target table and link keys. Join these with the
   Bookkeeping steps that produce/register the output. Keep MDM masters,
   RDM reference data and Silver transaction/prepared data as distinct store
   paths; do not imply that every record passes through every one of those stores.
5. Cross-check the catalog plan for emitted assets, pipeline definitions
   and dataset/field lineage, then use read-only catalog check/readback for
   what the destination actually contains. The plan is configuration evidence;
   it is not run evidence.
6. Account for every source folder in both `rules/source-sequence.yaml` and
   its `source.yaml` Bookkeeping registration. A missing file, missing
   `bookkeeping` declaration or missing sequence entry is an unregistered
   source and a concrete gap. A sequence `target: null` means no source target
   is registered there; report it as not runnable through that declared
   target. For a runnable target, verify its steps and profiles against the
   Bookkeeping specification and implemented worker registry. Configuration
   alone does not prove a worker exists or that a run completed.

Report the trace as source → declared datasets/kinds → Bookkeeping steps →
MDM, RDM and/or Silver outputs, naming only the stores that configuration
actually connects. Include missing registrations, unsupported worker
profiles, absent lineage and unverified execution as separate gaps. Do not
call a catalog pipeline an operationally runnable or completed pipeline until
its Bookkeeping registration, worker support and run evidence are verified.

## Choose the catalog's own skill

Give the selected destination the same business inventory and evidence
requirements. Its skill owns native mapping, publication and readback:

| Destination | Its skill (its API, native objects, publication, local server) |
|---|---|
| OpenMetadata | [openmetadata](../openmetadata/SKILL.md) |
| Another catalog | a sibling skill of its own, `skills/<catalog>/SKILL.md`, laid out like [openmetadata](../openmetadata/SKILL.md) (mechanics, local server, readback) and qualified as [PORTABILITY.md](references/PORTABILITY.md) says |

Keep a catalog's mechanics out of this skill and its meaning out of the catalog's skill. Two catalogs side by side each keep
their own mapping from a logical key to their native identity (PORTABILITY.md): neither is the sole place a definition lives.

## Decisions, artifacts and handoffs

Take the approved model and vocabulary, checked source and quality
configuration, and the [governed path and evidence gaps](../data-governance/SKILL.md#decisions-evidence-and-handoffs).
Return a scoped inventory of logical identities, meanings, associations
and required evidence. Resolve meaning in its owning configuration:

- The words are `CONTEXT.md`. Changing a word is domain modeling.
- Class, entity type, code set and relationship type are
  [data-modeling](../data-modeling/SKILL.md).
- A new feed or a new entity type is [data-onboarding](../data-onboarding/SKILL.md).
- A change to a live mapping or a match is
  [refining-rules](../refining-rules/SKILL.md).
- A check or a fix is [data-quality](../data-quality/SKILL.md).
- Filed figures and fundamental measures are the financials skill. An
  instrument's identifiers and listings are the domain ark's security skill.
- How a merge decides is [mdm-engineering](../mdm-engineering/SKILL.md).
- A load, a recovery or a resource limit is
  [data-operations](../data-operations/SKILL.md).

Hand the inventory and its evidence limits to the selected destination.
It returns what it sent and what native readback confirmed; Data Catalog
judges which publication requirements that covers. An unwritten term stays
unprojected and an undeclared class stays untagged.

## Show the flow without operational clutter

Default to platform overview → pipeline → stage → field mappings. Show shared
steps once, referenced by all relevant pipelines. Keep field detail expandable.
Connect pipelines to their dataset lineage; a list of tasks alone is incomplete.
Keep data movement, transformation and control interactions visibly distinct.

- **Bookkeeping:** records successful artifact processing so work can resume from
  the last successful point.
- **Change Journal:** decides whether an artifact needs processing, avoiding
  unnecessary repeat work.

Give control links their own action labels; do not repeat data-stage names in
the control lanes. Derive those actions from configuration and verified behavior.
Show recorded evidence only when it matches the configured flow. Route
execution gaps and recovery to [Data Operations](../data-operations/SKILL.md);
route native mapping, publishing or readback gaps to the destination skill.
An unexecuted definition remains a definition.

## Qualify one connected example first

Use APIs or CLI for catalog qualification, not computer use or browser
automation. Reuse matching proof for the selected destination version,
configuration and scope. For new proof, follow [Testing](../testing/SKILL.md)
and get operator approval of each proposed scenario before writing its test
code or executing it. The destination skill owns authorized test writes and
cleanup.

Use a small isolated invented example connecting the model to assets and
pipeline or field lineage. Compare native readback by identity, association
and direction; require a wrong expected mapping to fail. Verify unchanged
repeat and exact test-owned cleanup without touching shared assets. Keep any
incomplete cleanup visible and stop further test writes until it is reconciled.

Have the operator review the first connected example before expanding a new
presentation. Reconciliation within the approved scope needs no new
presentation approval. Keep native proof distinct from a visual preview.

## Report publication as separate outcomes

For the selected scope, record:

1. **Plan:** what the approved configuration describes, without writing.
2. **Publish:** what the destination sent, including the removal of objects the plan no longer names. A link the destination derives for what it holds is reality and is kept, never dropped.
3. **Readback:** what a separate native read confirms for the same scope.

Use **pending** when only a plan exists, **partial** when a publish may have
partly applied or an API request/readback failed or drifted, **failed** when
planning or configuration prevented a publish attempt, and
**confirmed** only after a matching readback. Name the failed stage, summarize
the cause and state the next action. Do not call planned counts sent counts.
Report created and updated counts only when the publisher or API provides
reliable evidence for them; otherwise mark those counts unavailable.

Use the destination's logical name and version in public evidence. Apply
[Data Platform's secret rules](../data-platform/SKILL.md#hard-stops).
Do not create a shared glossary, a domain named `Shared`, or a `Shared` tag.

### Resume a publication

Use the existing source log's [Resume record](../data-platform/RESUME.md#the-record).
In `Phase`, record:

- **Logical inventory:** expected assets, definitions and associations by
  source and target. Reference the scoped inventory, plan and the approved
  configuration, quality and governed-path inputs each consumes, with SHA-256.
- **Destination:** logical instance, version and owned scope; identity mapping
  and its version, and qualification references. Record only public names and
  artifact references, not connection details.
- **Evidence:** separate plan, send and native readback outcomes. Bind each
  receipt or readback reference and hash to the inventory, destination and
  covered dimensions. Record gaps and the first unchecked action and owner.

Apply the [shared resume decision](../data-platform/RESUME.md#resume):

1. **Reuse** matching scoped evidence and take the first unchecked action.
   A send without confirmed readback leaves reconciliation unchecked. If
   effects are uncertain, the destination owner reads back the attempted
   scope before considering another write; do not resend to recover evidence.
2. **Reopen** only dependent work. Changed business inputs reopen the affected
   inventory and projection. A changed destination, mapping or reset reopens
   the affected native evidence, not unchanged meaning. Changed run evidence
   reopens only claims that used it. Keep earlier evidence under its own scope.
3. **Block** on missing required artifacts, unavailable readback or missing
   authorization for the next action. Route inventory gaps to the owning
   configuration or governance phase (Data Catalog for its own inventory),
   run gaps to Data Operations, and native gaps to the destination. Keep the
   action unchecked.

## Completion

Compare the logical inventory with native readback for domains and terms,
layer and asset meaning, pipeline and field lineage, quality definitions,
ownership and review state. Name required gaps and their next owner. A
quality definition establishes no result; use matching verified execution
evidence from [Data Operations](../data-operations/SKILL.md) for result claims.
Retain counts, configuration references, scope and the identity mapping so
the projection can be rebuilt. A different destination needs its own proof.
