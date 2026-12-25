---
name: semantic-views
description: Build the semantic views in AutoOntology, one per business domain, with the keys and joins a data profile bears out. Use when adding or changing a domain's tables, metrics, instructions or worked query, when AutoOntology joins tables wrongly or not at all, or when its primary keys or joins are missing.
---

# Semantic views in AutoOntology

A Semantic View is what AutoOntology is told about one business domain: its tables, how they join, its metrics, and the rules an answer must keep. It explores; it is not an input to a Trading Decision. Read `CONTEXT.md` first; [auto-ontology](../auto-ontology/SKILL.md) owns the server, its sources and its descriptions.

## How AutoOntology holds several domains

It holds **one model for a database**, and every question searches all of it. A view is made of these parts:

| Part | Held as | Read when answering |
|---|---|---|
| The domain's tables; a master view or reference view is in every domain that uses it, and no engine table is in any ([the context layer is reality](../auto-ontology/SKILL.md#source-scope-and-repeatable-sync)) | A zone, which only groups tables for browsing: it limits neither a question nor a person | No |
| Metrics | A SQL attribute on the term of the metric's table | Yes |
| A worked query that names masters and codes | A custom analysis | Cut short, with its description ([auto-ontology](../auto-ontology/SKILL.md#lessons)) |
| Primary keys and joins | One set for the model, shared by every view | Yes |
| What every answer keeps (the model's `ai_context` instructions), and each domain's instructions | One organization instruction | Yes, whole: put into every question's prompt |

A worked query and a metric reach a question only when its search finds them near the question, and then cut short; the organization
instruction reaches every question whole. So the script writes the model's instructions and every domain's into it, each domain's
under its name. Every question pays for its length: keep a rule to what makes an answer wrong. When a rule changes no answer, first
read in the application's code how much of it the model is shown.

So a domain's rules go in its instructions and metrics, never in the hope that its zone keeps another domain out.

## The profile feeds the keys and joins

**Claim no key or join the data does not bear out.** A spec's parent says which tables belong together, not which column joins them: a key column of the same name can be the child's own line number, and a join on it finds almost nothing without an error. The script measures each declared join on the store AutoOntology reads, every time it runs:

| Claim | Borne out when |
|---|---|
| Primary key | The store enforces it |
| Join to a parent | The fewest leading columns of the parent's key that are unique in the parent and that at least nine in ten of the child's rows find; a trailing line number alone never joins, since two tables' line numbers match by chance |

It refuses a join, and says why, when the child holds no row, when no leading part of the key is both unique and found, or when it takes several columns, since AutoOntology's link holds one. A refusal is a finding: correct the query that assumed the join, not the bar.

**A lookup with a filter is not a link.** A name is found through `master.identifier` by its `identifier_type` and value, then the entity type's master view on `entity_id`; a link cannot hold the filter, so the domain's worked query shows it. A code is read from its code set's reference view (`reference.ref_<code set>`), whose `code` a code column joins with no filter.

AutoOntology reads PostgreSQL keys from a view that hides them from a login that only selects, so an import finds none and clears any it held. Never widen the reader's rights for it.

## Declare a domain

A rule about a join names its trap: a master with an empty name, a masked identifier that matches nothing, a table of a
filing that repeats each of its rows.

A rule names exactly what it changes, since it is applied wherever its words fit: say which clause a column goes in and in
what place ("order by the figure; the key only breaks a tie"), and which figure changes sign, never a kind of figure.

A question's words steer the choice of domain: where a phrase of one domain's name also asks for another domain's figure,
say in the rules which one holds it.

Each ark's part of `destination/ontology/semantic-views.yaml` is one [Apache Ossie](https://ossie.apache.org/) semantic model
(core-spec 0.3); `tests/fixtures/ossie/ossie-schema.json` is the official schema it is checked against.

| Ossie place | Write |
|---|---|
| The model's `ai_context.instructions` | What every answer keeps, whatever its domain, as a [numbered list](#write-the-instructions-as-a-numbered-list) |
| A dataset whose `source` is a query, named for the domain | The domain's worked query: one business question in `ai_context.examples`, its full query (with the master-view and reference-view lookups the domain needs) as the `source`, the domain in `description`, and in `ai_context.instructions` what makes an answer wrong: which filter comes before a sum, each figure's unit and currency as its spec gives them, what a code value means, what may repeat. The domain's tables are the ones its SQL names. A question is shown only the query's first 500 characters, so a longer one is refused |
| A `metrics` entry of a table's dataset (`source: {kind: table, identifier: [schema, table]}`) | A name no other metric uses, a description that names the filters it needs, the aggregate as `expression.sql`, and the domain as its one `extended_metadata.group_labels`. Keep the [additivity](../data-modeling/DIMENSIONAL.md#additivity-declare-it-for-every-measure): never sum a ratio, nor a balance over time |
| `relationships` | A join between two silver tables that no spec declares as parent and child |

Write standard SQL on the silver tables, the master views and the reference views; a master view shows the attributes its Gold dimension declares. Use only Certified silver tables, and never a masked column's value: a query may join or group on it, and selects none, since AutoOntology returns the SQL and its rows to readers. Run each statement as the catalog reader before declaring it, and read the result as a person in that business would.

## Write the instructions as a numbered list

Every question pays for the organization instruction, so it is token-efficient Markdown, numbered 1, 1.1, 1.1.1:

```
1 Every answer
1.1 Show names, never identifiers
1.1.1 code: its label from the code set's reference view
2 Company fundamentals
2.1 Measure: filter one measure and fiscal_year; never sum it
```

- **The script numbers.** Declare a literal block (`|-`) of `- rule` lines, each with `  - detail` lines under it; section 1 is the
  model's, then one section for each domain. A line that is neither is refused. Never type a number: one rule added would move the rest.
- **One rule a line, one idea a rule.** Lead with the subject, then the filter, column or value to use. Drop articles, reasons and
  politeness; keep the exact table, column and code.
- **A detail only narrows its rule.** A third idea is a rule of its own; there is no fourth level.
- **State a rule once:** in section 1 when two domains need it, else in its domain.
- **Shorten without losing meaning.** Cut every word that changes no query. Keep every table, column, code, filter,
  exception and which rule wins. Use `=`, `;` and `()` for words; examples only where a rule fails without one.
- **A line over 160 characters holds two ideas:** split it, or move its narrowing into a detail.
- **No two rules disagree.** Before adding one, find the rules and metric descriptions on the same table or word, and
  change them in the same edit; a general rule names its exception.
- **After a rewrite,** count the characters before and after, and ask each changed domain's questions again.

## Put it in, and check it

From a checkout with the rules assembled:

```sh
export PYTHONPATH=.
views() { uv run --no-project --with pyyaml --with sqlalchemy --with 'psycopg[binary]' python <this skill's folder>/scripts/semantic_views.py "$@" --auto-env "$AUTO_ONTOLOGY_DIR/.env" --reader-env "$CATALOG_READER_ENV"; }   # and AUTO_ONTOLOGY_URL ([auto-ontology](../auto-ontology/SKILL.md))
views check    # changes nothing
views apply    # backs up AutoOntology's database, adds what is missing, reads it back
views save --snapshot <folder>   # backs up AutoOntology's database, then writes its Apache Ossie export (model, ontology, mapping) into the folder
```

1. `check`. Read every refused join.
2. Prove the [embedding model](../model-gateway/SKILL.md#serve-the-embedding-model-on-this-machine) answers: each metric and query is embedded.
3. `apply`, on the operator's word for a live server. It needs the feed's saved token. A second `apply` adds nothing.
4. **Ask a question of each changed domain** and compare the answer with the same figure computed straight from the store. A view that reads back proves the write, not the answer.

Run `apply` again after every sync: an import clears the keys. It removes a worked query of ours no longer declared (its description starts with a declared view's name), so a reworded question replaces its old query; a metric or zone dropped or renamed in the declaration, and a whole view taken out, are deleted in AutoOntology by hand. To undo a run, restore the backup it names into AutoOntology's own database.

`save` stops after the backup, naming AutoOntology's reason, when AutoOntology cannot express its model as Ossie: its converter
needs every column a relationship joins on to be in exactly one term of that table. Put the column in the term it belongs to with
`views place --table <schema.table> --column <column> --term <term>`: it backs up, adds the column with the rules' definition, replaces
nothing, and reads back one attribute gained and none lost. Then save again.

## When a question is answered wrongly

Trace and fix it by [answer-accuracy](../answer-accuracy/SKILL.md). In this platform:

- A lookup that takes too many steps is a master view, or an attribute added to its dimension.
- A general business rule goes in the model's instructions. `check` shows whether they are held.
- An expected query is changed only after the old and the new one are both run on the store.

## Completion

`check` exits 0, each refused join is explained, and a question in each changed domain matches the store. Name each domain that stops short.
