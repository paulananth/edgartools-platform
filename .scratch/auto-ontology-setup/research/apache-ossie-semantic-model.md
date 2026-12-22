# Apache Ossie semantic model and the AutoOntology converter

Research for moving `arks/finance/destination/ontology/semantic-views.finance.yaml` into Ossie without losing what AutoOntology uses.
Read-only: public GitHub files, the running `auto-ontology` container's installed converter, and the local AutoOntology checkout. No SEC or data-provider request.

Sources used (all on the `main` branch of apache/ossie unless noted):
- `core-spec/ossie-schema.json` (https://github.com/apache/ossie/blob/main/core-spec/ossie-schema.json), JSON Schema, `$schema` 2020-12.
- `core-spec/spec.md` (https://github.com/apache/ossie/blob/main/core-spec/spec.md), states `Version: 0.3.0.dev0` (line 24).
- `core-spec/extended_metadata.md`, `extensions/nonportable_extensions.md`, `extensions/vendors.md`, `docs/spec_changes.md`.
- Converter: `/opt/venv/lib/python3.12/site-packages/ossie_nvidia_auto_ontology/native_converter.py` (3137 lines), `ontology.py` (506 lines), `converter.py` (42 lines), inside container `auto-ontology`. Its `OSSIE_VERSION` is `0.3.0.dev0`.
- AutoOntology checkout: `/Users/aneenaananth/projects/auto-ontology/auto_ontology/server/model_interchange/service.py` and `schemas.py`.
- Repo skill that writes the views: `/Users/aneenaananth/projects/edgartools-platform/skills/semantic-views/scripts/semantic_views.py` (`wanted_views`, `put`) and `skills/semantic-views/SKILL.md`.

Version note: the only Ossie spec on `main` is `0.3.0.dev0`, marked "DRAFT version ... schema may change before 0.3.0 is released" (spec.md line 22). The tags list has no 0.3.x release (`gh api repos/apache/ossie/tags`: only `osi-0.1.1-rc1`). Whether a 0.3.x release exists is **unverified**; this file describes `0.3.0.dev0`.

Repo file note: the file has two top-level keys, `semantic_joins` and `semantic_views` (lines 3 and 6). No `semantic_rules` key exists in it or in the skill or scripts (grep found none), so this file does not cover that key.

---

## 1. Exact schema (0.3.0.dev0)

Source: `core-spec/ossie-schema.json`, root `required: [version, name, datasets]`, `additionalProperties: false`. Structure also in `core-spec/spec.md` sections "Semantic Model", "Datasets", "Relationships", "Fields", "Metrics", "Non-portable Extensions".

**Root** (spec.md#semantic-model; schema `$defs/SemanticModel`): `version` (string, required), `name` (required, identifier), `description`, `ai_context`, `datasets` (required, array), `relationships`, `metrics` (model-scoped), `nonportable_extensions`. Nothing else is allowed.

**Dataset** (`$defs/Dataset`, required `name`, `source`): `name`; `source` (a table reference, `{kind: table, identifier: [parts...]}`, or a string meaning query; spec.md#datasets); `primary_key` (array of field names); `unique_keys` (array of arrays of field names, minItems 1); `description`; `ai_context`; `fields` (array); `metrics` (dataset-scoped array, `$defs/Metric`); `nonportable_extensions`. Field names and metric names share one namespace within a dataset.

**Field** (`$defs/Field`, required `name`, `expression`): `name`; `expression`; `dimension` (object, only `is_time` boolean); `label`; `display_name`; `description`; `datatype` (enum `String, Integer, Decimal, Float, Boolean, Date, Time, DateTime, DateTimeTz, Opaque`); `ai_context`; `extended_metadata` (`default_aggregation`, `default_time_granularity`, `hidden`, `group_labels`); `nonportable_extensions`.

**Expression** (`$defs/Expression`): object with `sql` (OSSIE_SQL_2026, the only portable form) and/or `nonportable_dialects` (list of `{dialect, expression}`, minItems 1). Either is required; no other key allowed. Dialect and vendor names are free strings (`$defs/Dialect`, `$defs/Vendor`).

**Relationship** (`$defs/Relationship`, required `name, from, to, from_columns, to_columns`): `name`, `from`, `to` (dataset names), `from_columns`, `to_columns` (field names, same length), `cardinality` (`ManyToOne` | `OneToOne` | `OneToMany`; absent means ManyToOne, spec.md#cardinality), `ai_context`, `nonportable_extensions`. No `description` key is allowed.

**Metric** (`$defs/Metric`, required `name, expression`): `name` (unique across the model for model-scoped metrics), `expression`, `display_name`, `description`, `datatype`, `ai_context`, `extended_metadata` (`desired_direction` higher_is_better | lower_is_better | neutral; `hidden`; `group_labels`), `nonportable_extensions`.

**nonportable_extensions** (spec.md#non-portable-extensions; `$defs/NonportableExtension`, required `vendor_name`, `data`, no other keys): a list of `{vendor_name: string, data: object}`. `data` must be JSON-representable; the core schema defines no keys under `data`. "Consumers MUST preserve `data` they do not understand and MAY ignore it." Core semantics must not depend on it.

## 2. What `ai_context` may hold

Source: `$defs/AIContext` in the schema and spec.md#ai-context-structure.

- `ai_context` is either a string or an object.
- The object's recommended keys: `instructions` (string, "Instructions for AI on how to use this entity"), `synonyms` (array of strings, "Alternative names and terms"), `examples` (array of strings, "Sample questions or use cases"). `additionalProperties: true`, so other keys are allowed.
- It is allowed on: the root (`SemanticModel`), datasets, fields, relationships and metrics (each lists `ai_context` in its `properties`).
- So the spec does have a slot for **sample questions** (`examples`) and for **instructions**, at the model, dataset, field, relationship and metric level.

## 3. One file, or several; grouping by domain

- "Each JSON or YAML document represents exactly one semantic model. ... For bulk exchange, use separate model documents. This specification does not define a bundle format or cross-model references." (spec.md#semantic-model, line 89-95.)
- Splitting a multi-model file means one document per model; "never silently select only the first model or overwrite a file when splitting a document" (spec.md#migrating-earlier-document-shapes).
- So a model cannot span files. Several models can be several files, but no reference between them is defined.
- Domain or subject grouping: no hierarchy exists. The only grouping is `extended_metadata.group_labels` on fields and metrics, described as "UI groups, such as folders. Not a hierarchy" (schema; spec.md#group-labels line 660-662; extended_metadata.md line 59: "Hierarchies are out of scope"). Groups are not defined for datasets, relationships or the model. `hidden` and `group_labels` change no query result.
- Ontology mapping documents are separate documents (`ontology/`, not read here). `docs/spec_changes.md` line 66: "At most one mapping document per semantic model and ontology."

## 4. A worked question with its SQL

- Not a first-class construct. Nearest portable places: `ai_context.examples` (sample questions, a list of strings, no SQL) on a metric or the model.
- A metric's `expression` is one `OSSIE_SQL_2026` expression over fields (aggregate form), not a full SELECT with joins to other tables.
- Full SQL can be carried only in a vendor `nonportable_extensions` `data` object. Spec says that is non-portable (spec.md#portability rule 2: "Behavior defined only through extensions is non-portable").

## 5. The converter (ossie_nvidia_auto_ontology)

Vendor name written: `NVIDIA_AUTO_ONTOLOGY` (`native_converter.py`, constant `NVIDIA_AUTO_ONTOLOGY_VENDOR`; legacy `NVIDIA_GSF` and `GSF` read too).

### 5a. AutoOntology native document to Ossie (`convert_auto_ontology_to_ossie`, native_converter.py:637-907)

The native document is `{data_layer, semantic_layer, zones}` (`_parse_auto_ontology`, lines ~1883-1915). Semantic layer has `terms`, `semantic_fks`, `sql_attributes` (groups `manual`, `table`, `sql`, `bridge_table`) and `custom_analyses`.

| AutoOntology | Ossie output | Notes (source) |
|---|---|---|
| term (one per table) | dataset: `name` (identifier), `source` "db.schema.table", `description`, `primary_key` from table pk, `unique_keys` from sampled unique columns, `fields` | Term must represent exactly one table (lines ~690-705). Term name kept as `ai_context.synonyms` only if the identifier differs (`_with_original_name`, lines ~1443-1451). |
| column attribute | field: `expression` = the column, `datatype` mapped from SQL type (`_OSSIE_DATATYPE_BY_SQL_TYPE`), `description` | |
| SQL attribute (any group) | field with `expression` (OSSIE_SQL_2026) and `datatype: Boolean` when it is a filter; `nonportable_extensions` entry `entity: sql_attribute` with `id`, `sql`, `sql_source`, `sql_column_is`, `term_id`, `ossie_expression` | lines ~738-830 |
| custom analysis | model-root metric: `name` = identifier from the analysis name (original spelling kept as `ai_context.synonyms`), `expression` (the SELECT item, requalified), `description`, `nonportable_extensions` entry `entity: custom_analysis` with the full `sql` | lines ~844-880 |
| semantic FKs, joins, foreign keys | relationships `from`, `to`, `from_columns`, `to_columns`, `cardinality` | `_relationships_from_auto_ontology` (~1577-1785) |
| zones | not written as Ossie fields; stored whole in the model-level `nonportable_extensions` entry `data.native_document` (`zones`, `data_layer`, `semantic_layer`) | line ~632 and ~894 |
| model `name` | `model_name` argument, else the one database name, else `auto_ontology_model` | lines ~890-900 |
| model `description`, `ai_context` | none written | |

### 5b. Ossie to AutoOntology native (`convert_ossie_to_auto_ontology`, native_converter.py:294-636)

- Root keys accepted: `version, name, description, ai_context, datasets, relationships, metrics, nonportable_extensions` (`_parse_ossie`, line ~1937). `ai_context` is accepted but never read (grep for `ai_context` in the converter finds only the export-side synonym write and this whitelist).
- Read: `datasets` (name, source, description, primary_key, unique_keys, fields: `expression`, `datatype`, `description`, the NVIDIA `entity` extension), `relationships` (~line 345), and **model-root `metrics` only** (~line 390). Dataset-scoped `datasets[].metrics` are not read by the converter.
- Metric `description` and `expression` are read; the metric's SQL is taken from its NVIDIA extension `sql` when the expression is unchanged (~lines 562-605).
- The model-level NVIDIA extension supplies `native_document`, which restores zones, term ids and names, and the catalog (`_native_snapshot`, `_index_native_document`). Without it, zones are empty (`native.get("zones") or []`, ~line 632) and the converter rebuilds from Ossie alone.
- Other vendors' extensions: the converter reads only the NVIDIA entry (`_auto_ontology_extension_data`, ~line 3000). Whether other vendors' data is preserved on round-trip: **unverified** (not read; not written back by this code path).

### 5c. What is dropped on import (Ossie to AutoOntology), by key

- Model `ai_context` (instructions, synonyms, examples): accepted, never read. **Dropped.**
- Dataset `ai_context`, relationship `ai_context`, metric `ai_context` (instructions, examples, synonyms): not read. **Dropped.** Field `ai_context`: not read; the native name comes from the snapshot or the identifier, so field synonyms are **dropped**.
- Dataset-scoped `datasets[].metrics`: not read. **Dropped.**
- `display_name`, `extended_metadata` (`group_labels`, `hidden`, `desired_direction`, `default_aggregation`, `default_time_granularity`), `dimension`, `label`, relationship `description`: not read. **Dropped.** (Relationship `description` is not in the schema anyway.)
- `datatype: Opaque` and types outside the ten: not mapped back (spec.md#data-types; converter `_SQL_TYPE_BY_OSSIE_DATATYPE` has no Opaque).
- Metric `description`: read and kept, so **kept**.
- A custom analysis's question text: the analysis name is an identifier in Ossie (`_ossie_identifier`, line ~1415: lowercase, words joined with underscores). The original text is kept only as `ai_context.synonyms` on export and in the native snapshot. On import it is restored only from `native_document`; a Ossie file edited without the snapshot loses it.

### 5d. How the repo's AutoOntology writes map (skills/semantic-views/scripts/semantic_views.py, `wanted_views`)

The repo script writes to AutoOntology's own API, not the native document:

- zone = `{name: Domain title, description: view.description, items: table ids}`. Maps to Ossie: **no place**; survives only in `data.native_document.zones`.
- custom analysis = `{name: view.question, description: "Domain title: " + view.instructions, sql: view.sql}`. Maps to Ossie: a model metric whose `name` is the question's identifier, `description` holds the instructions (kept), `sql` is in the NVIDIA extension (kept). The question text survives only as `ai_context.synonyms` and the native snapshot.
- metric = SQL attribute on the term of its table, with `description`; maps to a dataset field with a NVIDIA `sql_attribute` extension (kept when the native snapshot is present).
- keys and joins = `catalog_table.pk` and `column__semantic_fk` rows; maps to `primary_key` / `unique_keys` and relationships (kept; joins are one per table pair).

## 6. Recommended Ossie layout for this repo

One Ossie document per ark domain set, or one per ark, since a document is one model: the ark's model is the set of datasets its views use. Each view's content placed as follows:

| Repo content | Ossie place | Survives an Ossie import? |
|---|---|---|
| `semantic_joins` (child, parent, columns) | `relationships` (`from`, `to`, `from_columns`, `to_columns`, `cardinality`) and `primary_key` / `unique_keys` on datasets | Yes |
| view `description` (domain purpose) | No per-domain place in Ossie. Keep it in the repo file and in the zone (native document); optionally prefix it to the `description` of the domain's dataset | Dataset `description` yes; the zone copy only via the native snapshot |
| view `instructions` | the `description` of each metric the domain owns (the converter writes the analysis description there) | Yes (metric `description` is read) |
| view `question` | `ai_context.examples` on the domain's metric (the spec's "sample questions" slot), and the question as the metric `name` identifier | `examples` no; name yes but the text is lost unless the snapshot stays |
| view `sql` (worked query) | `nonportable_extensions` `vendor_name: NVIDIA_AUTO_ONTOLOGY`, `data: {entity: custom_analysis, sql: ..., sql_column_is: [...]}` on that metric | Only with the NVIDIA extension read by the converter |
| `metrics` (name, description, sql) | a dataset field with `expression` (the SQL attribute) and the metric `description` on a model-root metric | Yes, with the NVIDIA `sql_attribute` extension |
| domain grouping (zones) | `extended_metadata.group_labels` on fields and metrics (portable, not a hierarchy) | **No**: not read by the converter. Zones survive only in `data.native_document.zones` |
| organization instructions (a rule across all domains, e.g. "sum never adds ratios") | the model `ai_context.instructions` (spec-valid) | **No**: converter drops model `ai_context`. Put in each metric's `description`, or keep in the repo file as the source of truth |

What has no Ossie place: a domain or zone hierarchy (only UI `group_labels`, not read), the worked SQL except as a vendor extension, the question text as anything but a name or `examples`, and dataset-scoped metrics on import. Each of these should live where the converter reads it: instructions in metric `description`; worked SQL and zones in the NVIDIA extension via the native snapshot; the question in the repo file and in `ai_context.examples` for the portable copy.

Simplest workable mapping (KISS): keep `semantic_views.finance.yaml` as the source of truth in the repo (the semantic-views skill already writes from it), and generate the Ossie document from it. Then the Ossie file is an export, and nothing in it needs to round-trip back to AutoOntology. This is consistent with "one model per database" in the skill.

## Unverified or not checked

- Whether a 0.3.x Ossie release exists beyond `0.3.0.dev0` on `main`.
- Preservation of non-NVIDIA `nonportable_extensions` on the converter's round trip.
- Whether the converter refuses a custom analysis whose SQL names a table outside the model's datasets (validation at `_validate_auto_ontology_sql_databases`, ~line 1280; not traced in full).
- The full body of `_relationships_from_auto_ontology` (~1577-1785) and `ontology.py` (ontology/mapping output), read only in part.
