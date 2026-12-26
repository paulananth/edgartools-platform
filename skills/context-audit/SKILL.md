---
name: context-audit
description: The rules for building the context a question-answering service reads (instructions, definitions, metrics, worked queries, views) and the audit that holds it to them - one fact one copy, each rule once, no contradiction. Use before adding or changing context, a view or a table the service reads, when answers go wrong from context, or when asked to audit context.
---

# Context audit

Every rule for building context is here, once. A skill that builds context links here and states none of them again.

## 1 One fact, one copy

Definitions change; data is never copied (operator: "one fact cannot have two copies").

- The service reads each fact from one place. A second table, view or export holding it gives a query two places to
  read, and it takes the wrong one.
- "Latest", "one row per thing", "yes if any filing says so" are definitions over the one table: a rule or a metric.
  Never a view that repeats the table.
- A view that **replaces** its table (the reader is not granted the table, as when a column is hidden) is one copy.
- A lookup by identifier, and a match from a row to its master, hold ids only: they copy no fact.
- A column the service reads in two tables is one fact when both say it of the same thing. Show it in one.

## 2 One definition, and never a typed value

- A term is defined in one place. Where one word means two things, each definition says which ("a private fund is ...",
  "shares a manager owns"), never the bare word.
- **Type no value the store holds.** A rule names the column, `{schema.table.column}`, and
  [applying the views](../semantic-views/SKILL.md) reads its values: a typed list goes stale and offers values that match
  nothing. Write only what a value means, where its name does not say it.

- **A metric is the one place its formula is written**; a rule names the metric. A formula has to type the values it picks
  (`line_item = 'capex'`): the store check proves the column holds each.

- **Every metric says how it adds up** ([additivity](../data-modeling/DIMENSIONAL.md#additivity-declare-it-for-every-measure)), in
  its description, where the query writer reads it, in one of three sentences:
  - additive (a flow): "Adds across <what>."
  - semi-additive (a balance, or a count of one period's reports): "Add across <holders>, never across <periods or dates>."
  - non-additive (a ratio, a median, a distinct count): "Never add it ..."; positions of one fund: "Add the positions of one
    fund only".
  The script fails on a metric with none. Which of the three is right is judged by hand: a balance at a date is never a flow.

## 3 Write a rule

The instructions every question carries are token-efficient Markdown, numbered 1, 1.1, 1.1.1:

```
1 Every answer
1.1 Show names, never identifiers
1.1.1 code: its label from the code set's reference view
2 Company fundamentals
2.1 Measure: filter one measure and fiscal_year; never sum it
```

- **A script numbers.** Declare a literal block (`|-`) of `- rule` lines, each with `  - detail` lines under it. Never type
  a number: one rule added would move the rest.
- **One rule a line, one idea a rule.** Lead with the subject, then the filter, column or value to use. Drop articles,
  reasons and politeness; keep the exact table, column and code.
- **A detail only narrows its rule.** A third idea is a rule of its own; there is no fourth level.
- **State a rule once:** in section 1 when two domains need it, else in its domain.
- **Shorten without losing meaning.** Cut every word that changes no query. Keep every table, column, code, filter,
  exception and which rule wins. Use `=`, `;` and `()` for words; examples only where a rule fails without one.
- **A line over 160 characters holds two ideas:** split it, or move its narrowing into a detail.
- **No two rules disagree.** Before adding one, find the rules and metric descriptions on the same table or word, and
  change them in the same edit; a general rule names its exception.
- **A rule is applied to every question whose words it matches.** Before adding one, search the declared questions for its
  trigger words and read each match: the rule must be right for all of them, or name what it is limited to ("one fund's
  positions", never "the top N"). Two rules that can both apply to one figure say which wins.
- **Name the trap** a rule guards against: a master with an empty name, a masked identifier that matches nothing, a table
  of a filing that repeats each of its rows, a table that holds only matched rows.
- **Name exactly what changes**, since a rule is applied wherever its words fit: say which clause a column goes in and in
  what place ("order by the figure; the key only breaks a tie"), never a kind of figure.
- **Words steer the domain:** where a phrase of one domain's name asks for another domain's figure, say which holds it.
- **After a rewrite,** count the characters before and after, and ask each changed domain's questions again.

## 4 A rule comes from a cause, never from a question

- Never write a question's answer, names or numbers into a rule or an example.
- A rule must be right for the next question of its kind. If it serves one question only, it is not a rule.
- Fix a wrong answer by [answer-accuracy](../answer-accuracy/SKILL.md): it names the cause and where the fix goes.

## 5 Claim only what the data bears out

- Keys and joins: measured on the store ([how](../semantic-views/SKILL.md#the-profile-feeds-the-keys-and-joins)).
- A column's definition states its unit, its empty value and what key counts things in it. The rules own definitions;
  a description the service's model wrote is a proposal ([feed](../auto-ontology/SKILL.md#feed-definitions-what-an-insight-claims)).
- A stored rule is not a shown rule: the service can cut descriptions short. Put what every answer keeps where it
  arrives whole ([lesson](../auto-ontology/SKILL.md#lessons)).

## 6 Questions are context

The declared questions of an Ark are part of its context: each held once, in the Ark, and audited with the rest.

- Each passes the usefulness test ([business-question-designer](../business-question-designer/SKILL.md#is-the-question-worth-asking)).
- **A graded question's answer is never shown to the service.** A question it has been shown with its query no longer
  measures anything: take it out of the graded set.

## 7 Audit

```sh
uv run --no-project --with pyyaml python <this skill's folder>/scripts/context_audit.py \
  --views <semantic views yaml> [--views ...] --questions <question yaml>
```

It fails on a rule line stated twice, a term defined twice, a question declared twice, a metric named twice, one formula under
two names, a rule that repeats a metric's formula, a ratio or median whose description does not say "never add" and a metric that does
not say how it adds up; a test runs it on the declared context.
[`semantic_views.py check`](../semantic-views/SKILL.md#put-it-in-and-check-it) also fails on a metric that does not run on its
table or picks a value the column does not hold. Judge the rest by hand, in this order, and report each finding with its two places:

1. A fact readable in two places (section 1).
2. Two rules, a rule and a metric description, or two metric descriptions, that disagree.
3. A word one rule uses bare that another defines with a qualifier ("a fund" beside "a registered fund").
4. A rule that types a value the store holds, or names a table or column it no longer holds.
5. A rule that changes no query: cut it.
