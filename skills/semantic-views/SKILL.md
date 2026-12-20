---
name: semantic-views
description: Build the Explore-only Snowflake semantic views, one per business domain, from the Gold rules. Use when adding or changing a domain's facts, dimensions, joins, metrics or questions, drafting its Ossie YAML, certifying or deploying a semantic view, or adding verified queries for Cortex Analyst.
---

# Snowflake semantic views

A Semantic View is an Explore-only question contract for one business domain. It is not a physical denormalized table, not a query on Silver, and not an input to a Trading Decision. Read `CONTEXT.md` and ADR 0017 (`docs/adr/0017-semantic-view-is-explore-only.md`) first.

**One view per domain, never one for the platform.** A view holds only its domain's facts. An MDM master or RDM code set that several domains use is repeated in each view: a view depends on no other view, and each is certified and deployed alone.

## The four objects

| Object | Comes from | Rule |
|---|---|---|
| Fact | A Gold fact whose silver table is Certified | Several facts may sit in one view, each at its own grain. Two facts are never joined to each other; they meet only at a shared Dimension. |
| Dimension | The Gold view of an MDM master or an RDM code set | One master in two roles is two Dimensions, each named by its role. |
| Join | The fact's declared link to a master, or a column that holds a code | Many to one, to the Dimension's primary key, so it never multiplies the grain. |
| Metric | An aggregation over the facts | Names each column by its table. Keep the [additivity](../data-modeling/DIMENSIONAL.md#additivity-declare-it-for-every-measure): a ratio, a rate or a growth figure is never summed; a balance is never summed over time. |

## Build the drafts

```
python -m bezalel.gold.semantic write <folder>
```

Run it on an assembled install (`bezalel ark assemble`). It connects to nothing. It writes one Ossie YAML per domain and prints each one's tables, joins and metrics.

The declaration is `semantic_views` in the ark's part of `destination/gold/gold.yaml`. It says only what the rules do not already hold:

| Key | Write |
|---|---|
| `facts` | Each Gold fact and the few columns a question uses, not all of them. Its key, masters and times are added |
| `codes` | A column and the code set that gives it words, after checking the join below |
| `metrics` | A description and a standard SQL expression; no database's own function. Put a filter the metric always needs inside it (`CASE WHEN`), not in the instructions |
| `instructions` | What makes an answer wrong: which filter comes before a sum, each figure's unit and currency as its spec gives them, what a code value means, what may repeat, what the view cannot tell apart |
| `questions` | A few business questions the view must answer |

Definitions, keys, masters and times come from the Gold configuration and the silver specs. Correct a definition there, never in a draft.

A draft is refused for a fact whose table is not Certified, a masked column (a CUSIP, personal data), a metric over no number, and a name nothing declares. Fix the declaration, or certify the table in its source (`certified`, see [data-onboarding](../data-onboarding/SKILL.md)).

**Check a code join before declaring it.** Count, as a read-only login, the column's filled rows and those whose value is a code of the set. Declare the join only when they agree; a column that holds the label, or a filer's own words, stays a plain column.

## Where AutoOntology fits

AutoOntology holds its own model, over the MDM, RDM and Silver tables, and answers questions there ([auto-ontology](../auto-ontology/SKILL.md)). Its definitions are fed from the same rules. Do not take a semantic view from its export: the export is one model over Silver with no metrics, in a newer Ossie version than the warehouse takes, and it refuses a model with a join it can place on two terms. Use its answers to find questions and metrics worth declaring here.

## Certify and deploy

1. **A person certifies each domain's draft**, against the facts' grains, the metrics and the instructions. A passing test or a tool's output is not certification.
2. **Read the Gold views first**, as the Gold reader: every `source` in the draft answers `SELECT ... LIMIT 0` with the draft's columns. A view that exists can still fail, when its mirrored table is missing or Gold was not rebuilt after a rule changed. Stop on any failure.
3. **Create the view** with `SYSTEM$CREATE_SEMANTIC_VIEW_FROM_OSSIE_YAML('<database>.<schema>', <yaml>)`, on the operator's word for that schema, as the [deployer](../aws-snowflake-operations/SKILL.md). It has no check-only mode and replaces a view of the same name, keeping its grants. The database and schema are `gold` in `rules/snowflake.yaml`. Deploy the smallest domain first and read it back before the others.
4. **Read it back**: the procedure's answer, `DESCRIBE SEMANTIC VIEW`, the grants, and each metric against the same figure computed straight from the Gold view.
5. **Ask the questions.** Compare each generated SQL and result with an independent answer. Save a correct pair as a verified query; the Ossie format holds none, so they are added to the deployed view. A changed metric or column means certifying again and asking its questions again.

Serve questions through the Snowflake-managed MCP tool `CORTEX_ANALYST_MESSAGE`; never expose `SYSTEM_EXECUTE_SQL` there. Binding a view into the Agent Decision Surface is a separate decision this skill does not make.

## Completion

Each declared domain has a draft, a person's certification, a deployed view whose metrics match Gold, its grants, and its verified queries. Name each domain that stops short, and where.
